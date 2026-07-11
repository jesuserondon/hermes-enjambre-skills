# Lecciones de Orquestación — Sprint 3 (Portal IA, T18-T26)

**Fecha:** 2026-07-09  
**Propósito:** Lecciones aprendidas en la orquestación del Sprint 3, con énfasis en gaps de proceso y correcciones.

## Gaps identificados

| # | Gap | Síntoma | Corrección |
|---|-----|---------|------------|
| 1 | No se creó cron de seguimiento del Sprint 3 | Usuario preguntó "cómo vamos" repetidamente | Al lanzar sprint, crear `Seguimiento Contextual Sprint N` en jobs.json |
| 2 | No se detectó card bloqueada (W2-REVIEW) a tiempo | Usuario preguntó "cómo va el pipe" 7 min después del bloqueo | Polling cada 2-3 min de cards blocked/running del sprint |
| 3 | Dos cards W2-CB duplicadas | Reviewer revisó la equivocada y emitió falso rechazo | Verificar duplicados al lanzar sprint con `GROUP BY title HAVING cnt>1` |
| 4 | Reviewer se despachó antes de que el CB terminara | Reviewer dijo "no hay código" 13 min después de que el CB empezó | Verificar que CB padre esté `done` antes de permitir REVIEW `ready` |
| 5 | Cron `enjambre-event-bus` quedó pausado post-remediación | Usuario preguntó si había cron jobs activos | Post-remediación: verificar que los 3 crons esenciales estén `enabled=True` |

## Reglas para próximos sprints

| Regla | Implementación | Evidencia requerida |
|-------|---------------|---------------------|
| R-Briefing | `python3 -c "import json,uuid; d=json.load(open('/home/mentoria/.hermes/cron/jobs.json')); d['jobs'].append({...name:'Seguimiento Contextual Sprint N'...})"` | `grep "Sprint N" ~/.hermes/cron/jobs.json` |
| R-Monitoreo | `sqlite3 ~/.hermes/kanban.db "SELECT id,status FROM tasks WHERE status='blocked' AND title LIKE 'W%'"` c/2-3 min | Timestamp del bloqueo vs timestamp del reporte al usuario |
| R-NoDup | `sqlite3 ~/.hermes/kanban.db "SELECT title,COUNT(*) FROM tasks WHERE title LIKE 'W%' GROUP BY title HAVING cnt>1"` | IDs de cards duplicadas |
| R-Timing | Verificar `task_links` parent_id del REVIEW sea un CB en status `done`, no `running` | `task_events` que muestren REVIEW blocked con "no hay código" mientras CB aún corre |
| R-PostRem | `python3 -c "import json;d=json.load(open('.../cron/jobs.json'));[print(j['name'],j['enabled']) for j in d['jobs'] if j['name'] in ('enjambre-event-bus','kanban-watcher','enjambre-status-briefing')]"` | Todos deben mostrar `True` |

Ver archivo completo en el workspace: `portal-content-audit-2026-07-08/lecciones_orquestacion_sprint3.md` (11.5KB, 178 líneas).
