# Cron Jobs: jobs.json Backend Discovery (2026-07-09)

## El scheduler REAL

El scheduler de Hermes lee los cron jobs de `~/.hermes/cron/jobs.json`, **NO** de `hermes cron list` ni de `cron-scheduler.db` o `cron-jobs.db`. Esto se descubrió durante MoA Run 2 cuando:

1. `hermes cron list` → "No scheduled jobs"
2. `cron-scheduler.db` → 0 bytes, sin schema
3. `cron-jobs.db` → 0 bytes, sin schema
4. Pero `~/.hermes/cron/jobs.json` tenía **16 jobs** (7 activos, 9 paused)

## Implicaciones

| Lo que creías | Realidad |
|---------------|----------|
| `hermes cron list` muestra todos los jobs | Muestra solo jobs de un backend DIFERENTE y vacío |
| `cron-scheduler.db` contiene el estado | 0 bytes, no usado |
| No hay cron jobs activos | 7+ jobs activos en `jobs.json` (docker-watchdog, server-watchdog, auto-backup, etc.) |

## Cómo auditar correctamente

```bash
# NO USAR:
hermes cron list

# USAR:
python3 -c "
import json
j = json.load(open('/home/mentoria/.hermes/cron/jobs.json'))
print(f'{len(j[\"jobs\"])} jobs')
for x in j['jobs']:
    print(f'  {x[\"name\"]}: enabled={x[\"enabled\"]}, state={x[\"state\"]}, schedule={x[\"schedule\"][\"expr\"]}')
"
```

## Cómo inyectar crons (para scripts de remediación)

Usar Python con atomic rename para evitar corrupción del archivo. Ver `enjambre-autogestion § Cron Jobs: El scheduler real lee de jobs.json` para el código completo.
