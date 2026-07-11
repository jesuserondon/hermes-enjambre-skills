# Sprint Launch Checklist — Pre-flight OBLIGATORIO

**Fecha:** 2026-07-09
**Propósito:** Pasos que M3 debe ejecutar al lanzar un sprint, codificando R-Briefing + R-NoDup + R-PostRem + R-Timing + R-Monitoreo.

## Checklist de 5 pasos

```
PRE-LANZAMIENTO (Paso 2 del procedimiento canónico de meta-orquestador-v2)
  [✓] 2.1 Dispatcher vivo (`systemctl --user is-active hermes-gateway`)
  [✓] 2.2 Cards activas actuales conocidas (sqlite query)
  [✓] 2.3 Venv del profile destino existe
  [✓] 2.6 Spare profile con venv disponible si destino falla

LANZAMIENTO (Paso 3)
  [ ] 3.1 Cards creadas vía strategist o Kanban create
  [ ] 3.2 EVITAR duplicados — verificar tras creación:
        sqlite3 ~/.hermes/kanban.db "SELECT title, COUNT(*) FROM tasks
        WHERE title LIKE 'W%' AND status NOT IN ('archived')
        GROUP BY title HAVING COUNT(*) > 1"
        Si hay >1 → archivar el más reciente
  [ ] 3.3 CREAR cron de seguimiento del sprint (R-Briefing):
        Cron: name="Seguimiento Contextual Sprint N"
              script=enjambre-status-briefing.py
              schedule=*/8 * * * *
              deliver=telegram
              enabled=True
              state=scheduled
        Si se omite → el usuario no recibe telemetría proactiva
  [ ] 3.4 VERIFICAR crons esenciales activos (R-PostRem):
        enjambre-event-bus, kanban-watcher, enjambre-status-briefing
        Los 3 deben tener enabled=True
        Si alguno está False → activar inmediatamente

POST-LANZAMIENTO (Paso 5)
  [ ] 5.1 Esperar 60-90s, verificar que las cards pasaron a 'ready'/'running'
  [ ] 5.2 Polling cada 5 min mientras sprint activo (R-Monitoreo):
        sqlite3 ~/.hermes/kanban.db "SELECT id,status,assignee FROM tasks
        WHERE status IN ('blocked','crashed') AND title LIKE 'W%'"
        Si hay cards blocked → investigar y reportar al usuario antes de que pregunte
  [ ] 5.3 Watcher de cron activo: el cron de briefing está entregando cada 8 min
```

## Comandos exactos

### 3.2 — Detectar duplicados
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT title, COUNT(*)
FROM tasks
WHERE title LIKE 'W%' AND status NOT IN ('archived')
GROUP BY title
HAVING COUNT(*) > 1
"
```

### 3.3 — Crear cron de seguimiento
Patrón Python atómico con `json.load`+modify+`json.dump`+`os.replace`.
Ver ejemplo canónico en `meta-orquestador-v2` SKILL.md, Paso 3.

```python
import json, uuid
from pathlib import Path

JOBS = Path("/home/mentoria/.hermes/cron/jobs.json")
data = json.loads(JOBS.read_text())
new_job = {
    "id": uuid.uuid4().hex[:12],
    "name": "Seguimiento Contextual Sprint N",
    "script": "enjambre-status-briefing.py",
    "no_agent": True,
    "schedule": {"kind": "interval", "expr": "*/8 * * * *", "display": "every 8m"},
    "enabled": True,
    "state": "scheduled",
    "deliver": "telegram",
    "created_at": "...",
    # ... otros campos del schema de jobs.json
}
data["jobs"].append(new_job)

tmp = JOBS.with_suffix(".tmp")
tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
tmp.rename(JOBS)
```

### 3.4 — Verificar crons esenciales
```python
import json
data = json.load(open("/home/mentoria/.hermes/cron/jobs.json"))
ESSENTIAL = ["enjambre-event-bus", "kanban-watcher", "enjambre-status-briefing"]
for j in data["jobs"]:
    if j["name"] in ESSENTIAL:
        status = "✅" if j["enabled"] else "❌ PAUSADO"
        print(f"  {status} {j['name']}")
```

### 5.2 — Polling de cards bloqueadas
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT id, status, assignee, last_failure_error
FROM tasks
WHERE status='blocked' AND title LIKE 'W%'
ORDER BY id
"
```

## Señales de incumplimiento

Si en una sesión siguiente se observa:

- Sprint activo sin `Seguimiento Contextual Sprint N` cron → R-Briefing rota
- WX-REVIEW se bloquea y el reporte al usuario llega >10 min después → R-Monitoreo rota
- WX-CB aparece como 2 cards con mismo título → R-NoDup rota
- WX-REVIEW termina pero WX-TEST padre no estaba done → R-Timing rota
- enjambre-event-bus con `enabled=False` → R-PostRem rota

**Cada señal es un gap que esta checklist debió atrapar y no atrapó.**

## Anti-patrón

"Verifico solo lo que veo" — M3 espera a que el usuario pregunte para hacer polling. La checklist dice lo contrario: polling proactivo, reporte proactivo, defensa proactiva.
