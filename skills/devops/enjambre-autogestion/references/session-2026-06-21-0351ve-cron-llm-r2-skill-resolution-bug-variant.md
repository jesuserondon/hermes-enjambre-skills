# Sesión cron LLM 2026-06-21 03:51 VE — R-2 elevado on t_6a1cdbfa (A9 plan_fases.md)

## Contexto

Cron `enjambre-llm-pulse` (job `1eff8f596011`) inyectó al agente M3 un turno de diagnóstico con el protocolo obligatorio de `enjambre-autogestion`:
1. Lee estado real desde DB (`check_kanban_real.py`)
2. R-11+R-2 si hay `blocked` con `pid not alive` o `consecutive_failures >= 1`
3. R-2 también para `review-required` con archivos <30min
4. Verifica `ps aux | grep hermes`
5. Reporta solo si hay acción; si no, `[SILENT]`

## Hallazgo

`check_kanban_real.py` reportó 1 card activa:

```
💀 [running] cf=1 pid=2613145 vivo=False | strategist
   PLAN-SPRINT-REMEDIACION-A9-2026-06-21 (R2): plan_fases.md desde master global
   err: pid 2611933 not alive
```

La card llevaba **2 runs crashed** (#595 pid 2611933, #596 pid 2613145). El log mostraba:

```
Error: Unknown skill(s): multi-phase-orchestrator
Error: Unknown skill(s): multi-phase-orchestrator
Error: Unknown skill(s): multi-phase-orchestrator
Error: Unknown skill(s): multi-phase-orchestrator
```

## Diagnóstico (3 capas)

1. **Disco**: `ls /home/mentoria/.hermes/audits/tms-ebooks/A9/` → directorio VACÍO. `plan_fases.md` NO generado. **Deliverable perdido**.
2. **Sistema que carga**: la skill `multi-phase-orchestrator` SÍ está en `~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/SKILL.md` (verificado con `diff -q` contra `~/.hermes/skills/devops/multi-phase-orchestrator/SKILL.md` → sin output → idénticos). R37 ya aplicado.
3. **Causa raíz adicional**: `~/.hermes/profiles/strategist/config.yaml` tiene `toolsets: [kanban, hermes-cli]` — sin toolset que habilite carga de skills. El dispatcher valida ANTES del spawn, falla, mata worker.

**Conclusión**: la skill ESTÁ presente pero el profile no la CARGA. Distinto del bug F3.1 (R37 case A) y del bug R37 (case AplicaR37Aplica R37 — file missing). Esto es **R37b** (skill present but toolsets not loading). Ver `references/r37b-skill-present-but-not-loaded-2026-06-21.md` en `agent-discipline`.

## Secuencia aplicada (orden importa)

```bash
# 1. Verificar ps (Capa 4 del protocolo cron LLM)
$ ps -p 2613145 -o pid,etime,cmd
PID     ELAPSED CMD
# (sin output → muerto)

# 2. Ver runs consecutivos
$ hermes kanban runs t_6a1cdbfa
#    OUTCOME       PROFILE            ELAPSED  STARTED
# 1  crashed       strategist              1m  2026-06-21 03:50
#      ✖ pid 2611933 not alive
# 2  (running)     strategist             41s  2026-06-21 03:51
# → 2 runs crashed ya

# 3. R-11: reset consecutive_failures (por si el reclaim lo dejó en 1)
$ python3 -c "import sqlite3; \
  c = sqlite3.connect('/home/mentoria/.hermes/kanban.db').cursor(); \
  c.execute(\"UPDATE tasks SET consecutive_failures=0, last_failure_error=NULL WHERE id='t_6a1cdbfa'\")"

# 4. INTENTA unblock (FALLA — la card está 'running', no 'blocked')
$ hermes kanban unblock t_6a1cdbfa --reason '...'
cannot unblock t_6a1cdbfa (not blocked/scheduled?)

# 5. Reclaim manual del run huérfano
$ hermes kanban reclaim t_6a1cdbfa --reason 'pid muerto verificado con ps'
Reclaimed t_6a1cdbfa

# 6. ESPERAR al circuit breaker (max_retries=2). En ~90s la card transiciona
# running → blocked. Verificado vía query directa:
$ sqlite3 ~/.hermes/kanban.db "SELECT id,status,worker_pid,consecutive_failures FROM tasks WHERE id='t_6a1cdbfa'"
# ('t_6a1cdbfa', 'blocked', None, 2)
# → 4 crashes totales (#595,596,597,598), circuit breaker acted.

# 7. AHORA sí: unblock + complete con R-2 elevado
$ hermes kanban unblock t_6a1cdbfa --reason 'R-11+R-2: 4 crashes verificados...'
Unblocked t_6a1cdbfa: ...

$ hermes kanban complete t_6a1cdbfa \
    --result 'FAILED_NO_DELIVERABLE: 4 crashes consecutivos por Unknown skill(s) multi-phase-orchestrator. Skill existe en profile strategist/skills/devops/ pero config.yaml toolsets=[kanban,hermes-cli] no incluye carga. Plan_fases.md NO generado. Acción: reasignar a profile con toolsets completo o editar config.yaml strategist.' \
    --summary 'CARD CLOSED WITHOUT DELIVERABLE. Strategist profile cannot load multi-phase-orchestrator skill despite file present. Reassignment required.'
Completed t_6a1cdbfa

# 8. Verificación final multicapa
$ python3 ~/.hermes/scripts/check_kanban_real.py
=== KANBAN REAL (03:56:13 VE) ===
  archived       : 61
  done           : 289
--- ACTIVAS: 0 ---
=== TODO VERDE — sin intervención necesaria ===

$ ps aux | grep hermes | grep -v grep | wc -l
4
# (dashboard, gateway, pty-helper, mcp-n8n — todos vivos)
```

## Lecciones transferibles (3)

1. **El protocolo R-2 elevado (pitfall 6) tiene un gap temporal**: NO se puede `unblock` mientras la card esté en `running`. Hay que esperar al circuit breaker (max_retries crashes → transición automática a `blocked`) O usar `reclaim` + esperar O hacer UPDATE directo a `status='blocked'`. El orden correcto documentado en el nuevo pitfall 19 de `agent-discipline`.

2. **R37 (skill sync) es necesario pero NO suficiente** (R37b). El bug "skill file present + diff -q clean + dispatcher still fails" requiere diagnóstico de `config.yaml toolsets:`. Workaround: reasignar a profile con toolset skills.

3. **El pitfall 17 de `agent-discipline` documenta el orden de operaciones** para `hermes kanban create` con `--skill` custom, pero ANTES de eso hay que validar `toolsets:` del profile destino. Ese check falta en `kanban-preflight.py` (no verificado al cierre, propuesto en R37b).

## Estado al cierre (2026-06-21 03:56 VE)

- ✅ `t_6a1cdbfa` cerrada via R-2 elevado (status=done, cf=0, result honesto)
- ✅ `A9/plan_fases.md` confirmado ausente en disco (deliverable perdido, NO fabricado)
- ✅ `check_kanban_real.py` TODO VERDE, 0 cards activas
- ✅ 4 procesos core vivos (dashboard, gateway, pty-helper, mcp-n8n)
- ✅ Patch agregado a `kanban-orchestrator/references/skill-resolution-dispatcher-bug.md` con este caso
- ✅ Nueva skill reference `agent-discipline/references/r37b-skill-present-but-not-loaded-2026-06-21.md`
- ✅ Pitfalls 18 (R37b) y 19 (R-2 circuit-breaker timing) agregados a `agent-discipline/SKILL.md`
- ⚠️ PENDIENTE USUARIO: reasignar trabajo de plan_fases.md a profile con `toolsets` completo (default o mentoria)

## Skills cargadas en este turno

- `enjambre-autogestion` (esta skill umbrella)
- `agent-discipline` (R-2 elevado, R37, R37b)

## Referencias cruzadas

- `agent-discipline/references/r37-single-card-skill-sync-2026-06-21.md` — caso A (file missing)
- `agent-discipline/references/r37b-skill-present-but-not-loaded-2026-06-21.md` — caso B (file present, toolsets not loading)
- `kanban-orchestrator/references/skill-resolution-dispatcher-bug.md` — precedente general del bug, ahora con 2 casos (F3.1 y A9)
- `agent-discipline/SKILL.md` pitfalls 17, 18, 19 — recipes canónicas
- `enjambre-autogestion/SKILL.md` §R31 procedimiento canónico — protocolo del cron LLM aplicado en este turno
