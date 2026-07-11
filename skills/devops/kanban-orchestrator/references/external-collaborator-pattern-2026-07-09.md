# Patrón: Colaboración con Ingeniero Externo (Antigravity)

**Fecha:** 2026-07-09
**Contexto:** Antigravity (ingeniero de sistemas externo) y MentorIA (M3 orquestador) co-diseñaron plan de remediación para 40 hallazgos de infraestructura Hermes.

## Contrato de roles

| Rol | Hace | No hace |
|-----|------|---------|
| **M3 (orquestador)** | Provee inputs técnicos exactos (estructura `jobs.json`, schema cron DB, comandos de rollback, queries). Revisa el plan. Marca riesgos. Crea cards Kanban. | No ejecuta script del externo. No escribe el script de remediación. |
| **Externo (Antigravity)** | Escribe script de remediación. Detiene gateway con `systemctl --user stop`. Crea venvs. Aplica parches en staging. Smoke-testea. Despliega. | No ignora inputs de M3 (paths exactos, riesgos documentados). |

## Flujo

1. Externo propone plan
2. M3 revisa y ajusta: corrige killall→systemctl, agrega paso venvs, mejora smoke tests, propone sub-fases con rollback
3. M3 provee entregables técnicos que el externo integra en su script
4. Externo integra todo en un script determinista (`set -euo pipefail` + trap rollback)
5. Externo muestra script para revisión conjunta
6. M3 da luz verde o bloquea con razón específica
7. Externo ejecuta en producción

## Anti-patrón documentado

M3 preguntando "¿quién hará este plan?" en vez de definir roles al inicio. Acordar roles en el primer mensaje: externo escribe script, M3 provee inputs y revisa, externo ejecuta.

## Lecciones transferibles

- `killall -9 hermes` mata la sesión de M3 (corre dentro del gateway) — usar `systemctl --user stop`
- `hermes cron create` escribe en backend diferente al scheduler real (`jobs.json`)
- Scheduler real lee de `~/.hermes/cron/jobs.json`, no de `cron-scheduler.db` (0 bytes)
