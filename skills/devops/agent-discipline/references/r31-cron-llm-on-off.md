# R31-bis / R31-ter / R31-cuarto — Cron LLM ON/OFF

Patrón AgentSentinel: el LLM solo se invoca cuando hay razonamiento que aportar, no de rutina. La detección barata (bash `--no-agent`) repara lo mecánico; el LLM interviene solo cuando hace falta diagnosticar patrones emergentes.

## R31-bis (KICKOFF ON)

**Trigger**: enjambre arranca (≥1 card en `ready`/`running`/`blocked` que NO sea huérfana, ver R32).

**Acción**:
```bash
hermes cron resume $(cat ~/.hermes/state/cron-jobids.txt | grep llm-pulse | cut -d: -f2)
```

**Job ID canónico**: guardado en `~/.hermes/state/cron-jobids.txt` (formato `nombre:jobid`).

**Verificación**: `hermes cron list | grep enjambre-llm-pulse` debe mostrar `[active]`.

## R31-ter (CIERRE OFF)

**Trigger**: último card del sprint cierra (`done` acumulado = N, `ready`+`running`+`blocked` = 0).

**Acción**:
```bash
hermes cron pause $(cat ~/.hermes/state/cron-jobids.txt | grep llm-pulse | cut -d: -f2)
```

**Verificación**: `hermes cron list | grep enjambre-llm-pulse` debe mostrar `[paused]`.

**Hook recomendado**: `enjambre-auto-repair.sh` incluye check final (ver R35).

## R31-cuarto (Gate)

**Regla de oro**:
- ✅ ON solo cuando hay enjambre activo
- ❌ NUNCA `--no-agent` para el despertador (necesita inyectar turno a M3)
- ❌ NUNCA LLM para reparaciones mecánicas (esas van a `enjambre-auto-repair.sh`)

**Costo**:
- paused: $0
- active: ~$0.10/hora (~$2/día si corre 24h, $0-15/mes según duración)

## R32 — Card huérfana blocked

**Síntoma**: card `status='blocked'` con sus parents ya `done`.

**Diagnóstico**:
```sql
SELECT t1.id, t1.title, t1.status, t1.last_heartbeat_at
FROM tasks t1
WHERE t1.status='blocked'
  AND EXISTS (
    SELECT 1 FROM tasks t2
    WHERE t2.id != t1.id
      AND t2.status='done'
      AND t2.completed_at < t1.last_heartbeat_at
      -- heurística: el parent bloqueado referencia al done via body
  );
```

**Acción correcta**: `hermes kanban unblock <id>` (NO R-2 close, NO R-11 reset).

**Por qué**: NO es circuit breaker (cf=0). Es falta de dispatch — el dispatcher no la recogió porque cuando se bloqueó, sus parents no estaban done. Ahora que lo están, unblock la libera para el próximo tick.

## R33 — Leak de worker post-done

**Síntoma**: `worker_pid` existe en `/proc/<pid>` pero `status='done'` con `completed_at` >5min atrás.

**Diagnóstico**:
```bash
ps -p <worker_pid> && sqlite3 ~/.hermes/kanban.db "SELECT status, completed_at FROM tasks WHERE worker_pid=<pid>"
```

**Acción**:
- ❌ NO `kill` (Nivel 2, requiere OK)
- ✅ Dejar que `enjambre-stuck-detector` lo recoja si >45min
- ✅ Documentar en `~/.hermes/state/agent-pulse.json` con tag `pid_leak`
- ✅ Próximo dispatch reclamará con `--accept-hooks` y el viejo quedará en zombie

## R34 — Verificación real antes de R-2

Antes de cerrar card con R-2 (antipatrón `review-required` recovery), verificar código en disco:

```bash
# Para archivos específicos mencionados en el body
find <workspace_path> -name "<file_pattern>" -newer <card_created_at_timestamp>

# Genérico: archivos modificados en las últimas 6h del workspace
find <workspace_path> -type f \( -name "*.tsx" -o -name "*.ts" \) \
  -not -path "*/node_modules/*" -not -path "*/.next/*" \
  -mmin -360 -ls
```

Sin evidencia → NO completar.

## R35 — Gate R31-ter automático

Script `enjambre-auto-repair.sh` ya hace esto. Lógica:

```bash
ACTIVE=$(hermes kanban list --status ready,running,blocked --json 2>/dev/null | jq 'length')
RECENT_DONE=$(sqlite3 ~/.hermes/kanban.db "SELECT COUNT(*) FROM tasks WHERE completed_at > (strftime('%s','now') - 900)")
if [ "$ACTIVE" = "0" ] && [ "$RECENT_DONE" -gt "0" ]; then
  JOB_ID=$(cat ~/.hermes/state/cron-jobids.txt | grep llm-pulse | cut -d: -f2)
  hermes cron pause "$JOB_ID"
  echo "enjambre_closed=true" >> ~/.hermes/state/agent-pulse.json
fi
```

**Test E2E** (verificado 2026-06-19):
1. Crear 2 cards → enjambre activo → cron `[active]`
2. Cerrar ambas → esperar ≤5min → cron `[paused]`

## Caso real 2026-06-19 10:02 VE

Sesión ebook F2.3:
- t_49a9ae3c (qa-visual) → R-11+R-2 cerrado con código verificado (AppShell.tsx 06:25 VE)
- t_3fb938ee (code-reviewer) → unblocked (R32): parents t_7a05a7a5/t_640f8cb0/t_e181f8a8 done, era huérfana
- t_640f8cb0 → PID 4185097 vivo 1min CPU post-done (R33 leak detectado, esperar auto-repair)
- 2 `todo` esperando cadena (T3 tests + T4 QA) — dispatcher las recogerá tras T2.5 done

Gate R31 ON: 2 cards blocked/todo → enjambre activo → cron LLM `[active]` (correcto, NO pausar).