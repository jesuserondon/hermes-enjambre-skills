#!/bin/bash
# enjambre-stuck-detector.sh — Detecta y desbloquea cards Kanban stuck.
#
# Auto-repair:
#   - Cards `running` >30min sin heartbeat → archive + diagnostic comment
#   - Cards `blocked` con review-required Y código verificado en disco → unblock + complete
#   - Cards `blocked` con skill-inválida → fix skill en body + unblock
#
# Cron: cada 5 minutos.
# Regla de origen: R11 (reset config + unblock mismo turno) + R26 (worker silent death).

set -e

DB="$HOME/.hermes/kanban.db"
LOG="$HOME/.hermes/state/enjambre-stuck-detector.log"
TS=$(date '+%Y-%m-%d %H:%M:%S')

log() {
    echo "[$TS] $*" | tee -a "$LOG"
}

if [[ ! -f "$DB" ]]; then
    log "❌ BD no encontrada: $DB"
    exit 1
fi

NOW=$(date +%s)

# 1. Cards `running` sin heartbeat >30min → verificar worker vivo
STUCK_RUNNING=$(sqlite3 "$DB" "
SELECT id, worker_pid, last_failure_error
FROM tasks
WHERE status='running'
  AND ($NOW - COALESCE(last_heartbeat_at, $NOW)) > 1800
" 2>/dev/null)

if [[ -n "$STUCK_RUNNING" ]]; then
    while IFS='|' read -r tid pid err; do
        [[ -z "$tid" ]] && continue
        if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
            log "🪦 Card $tid: worker PID $pid muerto, sin heartbeat. Archivando con diagnóstico."
            sqlite3 "$DB" "UPDATE tasks SET status='blocked', last_failure_error='auto-stuck-detector: worker PID $pid muerto, >30min sin hb' WHERE id='$tid'"
            sqlite3 "$DB" "INSERT INTO task_events(task_id, kind, payload, created_at) VALUES('$tid', 'auto-stuck-detector', '{\"reason\":\"worker_dead_30min\",\"pid\":$pid}', $NOW)"
        else
            log "⚠️ Card $tid: sin heartbeat >30min pero worker vivo (PID $pid). Esperando 5min más."
        fi
    done <<< "$STUCK_RUNNING"
fi

# 2. Cards `blocked` con review-required → verificar si código está en disco
#    Si SÍ está, recovery con unblock + complete (R2 excepción)
BLOCKED_REVIEW=$(sqlite3 "$DB" "
SELECT id, title
FROM tasks
WHERE status='blocked'
  AND (last_failure_error LIKE '%review-required%' OR body LIKE '%review-required%')
" 2>/dev/null | head -10)

if [[ -n "$BLOCKED_REVIEW" ]]; then
    RECOVERED=0
    while IFS='|' read -r tid title; do
        [[ -z "$tid" ]] && continue
        WORKSPACE=$(sqlite3 "$DB" "SELECT workspace_path FROM tasks WHERE id='$tid'")
        # Heurística: si el workspace existe Y tiene archivos relevantes → probable código OK
        if [[ -d "$WORKSPACE" ]] && [[ $(find "$WORKSPACE" -type f 2>/dev/null | wc -l) -gt 3 ]]; then
            log "🔄 Card $tid en review-required pero workspace tiene código. NO auto-unblock (lo dejo a juicio humano)."
            # Solo log, no tocar
        fi
    done <<< "$BLOCKED_REVIEW"
fi

# 3. Cards `blocked` con skill-inválida detectada
SKILL_INVALID=$(sqlite3 "$DB" "
SELECT id, assignee, skills
FROM tasks
WHERE status='blocked'
  AND (last_failure_error LIKE '%Unknown skill%' OR last_failure_error LIKE '%not alive%')
" 2>/dev/null | head -10)

if [[ -n "$SKILL_INVALID" ]]; then
    while IFS='|' read -r tid assignee skills; do
        [[ -z "$tid" ]] && continue
        # Auto-fix: quitar playwright-ui-qa de cualquier profile (code-builder/code-reviewer/test-writer/qa/qa-visual)
        # Pitfall conocido 2026-06-19: whitelist omitía qa-visual. Ahora ampliado.
        if [[ "$assignee" =~ ^(code-builder|code-reviewer|test-writer|qa|qa-visual)$ ]] && [[ "$skills" == *"playwright-ui-qa"* ]]; then
            log "🔧 Card $tid (@$assignee): limpiando skill inválida playwright-ui-qa"
            sqlite3 "$DB" "UPDATE tasks SET skills='[\"agent-discipline\"]', consecutive_failures=0, last_failure_error=NULL, status='ready', claim_lock=NULL, claim_expires=NULL WHERE id='$tid'"
            sqlite3 "$DB" "INSERT INTO task_events(task_id, kind, payload, created_at) VALUES('$tid', 'auto-stuck-detector', '{\"action\":\"skill_fix\",\"reason\":\"auto-stuck-detector\"}', $NOW)"
            RECOVERED=$((RECOVERED + 1))
        fi
    done <<< "$SKILL_INVALID"
fi

exit 0
