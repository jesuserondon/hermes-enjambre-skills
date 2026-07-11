#!/bin/bash
# enjambre-skill-validator.sh — Detecta cards Kanban con --skills inválidas ANTES de spawn.
#
# Auto-repair: bloquea la card y comenta con corrección sugerida.
# Origen: R29 + Hermes issue #44675 + R31.
# Cron: cada 10 minutos.

set -e

DB="$HOME/.hermes/kanban.db"
LOG="$HOME/.hermes/state/enjambre-skill-validator.log"
TS=$(date '+%Y-%m-%d %H:%M:%S')

log() {
    echo "[$TS] $*" | tee -a "$LOG"
}

if [[ ! -f "$DB" ]]; then
    exit 0
fi

NOW=$(date +%s)

# Buscar cards `ready` con skills que ya sabemos incompatibles
INCOMPATIBLES=$(sqlite3 "$DB" "
SELECT id, assignee, skills
FROM tasks
WHERE status='ready'
  AND (
    (assignee IN ('code-builder','code-reviewer','test-writer','qa') AND skills LIKE '%playwright-ui-qa%')
    OR (assignee NOT IN ('qa-visual','ops-watch','maintainer') AND skills LIKE '%server-watchdog%')
  )
" 2>/dev/null)

if [[ -n "$INCOMPATIBLES" ]]; then
    while IFS='|' read -r tid assignee skills; do
        [[ -z "$tid" ]] && continue
        log "⚠️ Card $tid (@$assignee) tiene skill incompatible: $skills"
        log "   Bloqueando + comentando corrección..."
        # Usar Python con consultas parametrizadas (SQL injection safe)
        python3 - "$DB" "$tid" "$assignee" "$skills" "$NOW" << 'PYEOF'
import sqlite3, sys, json

db, tid, assignee, skills, now = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
conn = sqlite3.connect(db)
conn.execute("PRAGMA journal_mode=WAL")
try:
    conn.execute(
        "UPDATE tasks SET status='blocked', last_failure_error=? WHERE id=?",
        (f"auto-skill-validator: skill incompatible con @{assignee} (Hermes issue #44675)", tid)
    )
    payload = json.dumps({"issue": "incompatible_skill", "assignee": assignee, "skills": skills.strip()})
    conn.execute(
        "INSERT INTO task_events(task_id, kind, payload, created_at) VALUES (?, ?, ?, ?)",
        (tid, "auto-skill-validator", payload, now)
    )
    conn.commit()
finally:
    conn.close()
PYEOF
    done <<< "$INCOMPATIBLES"
fi

exit 0
