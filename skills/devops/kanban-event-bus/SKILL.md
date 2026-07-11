---
name: kanban-event-bus
description: 'Cablear el sistema de eventos Kanban (`task_events`) con handlers idempotentes. Patrón script-backed watcher que polla `task_events`, dispara handlers stand-alone según `kind` (completed, blocked, gave_up, crashed, etc.) + filtros (tenant, consecutive_failures, idle gap, db size), y mantiene idempotencia via `seen_id` en disco. ABSORBIÓ enjambre-event-bus (2026-06-23). CARGAR SIEMPRE que: (a) el usuario diga "cablea los handlers", "conecta el event bus", "dispara on_X automáticamente", o (b) se cree un nuevo handler en `~/.hermes/handlers/` que necesita ser activado, o (c) se quiera reemplazar un cron LLM-driven por uno script-backed.'
tags: [kanban, events, handlers, script-backed, post-refactor, 2026-06-23, event-bus, enjambre]
version: 1.1.0
created: 2026-06-23
updated: 2026-06-23
author: M3 (orquestador) — basado en el watcher `enjambre-event-bus.py` creado en sprint `skills-migration-2026-06-23`
related_skills: [devops:enjambre-autogestion, devops:meta-orquestador-v2, devops:agent-discipline, devops:kanban-worker]
metadata:
  hermes:
    tags: [kanban, events, handlers, script-backed, post-refactor, 2026-06-23, event-bus, enjambre]
    related_skills: [devops:enjambre-autogestion, devops:meta-orquestador-v2, devops:agent-discipline, devops:kanban-worker]
---

# Kanban Event Bus — Absorbió enjambre-event-bus (2026-06-23)

> **Nota de consolidación**: Esta skill absorbió el contenido de `enjambre-event-bus` (eliminada el 2026-06-23 durante la consolidación `skills-migration`). Para contexto del event-bus en la umbrella operativa, ver `skill_view('enjambre-autogestion')`.

## Cuándo cargar

- El usuario dice "cablea los handlers", "conecta el event bus", "dispara on_X automáticamente", "los handlers deben activarse"
- Hay un handler nuevo en `~/.hermes/handlers/` que necesita activación
- Se quiere reemplazar un cron LLM-driven por script-backed (recomendado siempre)
- M3 está diagnosticando por qué un handler no se disparó

## El patrón en 3 capas

```
┌─────────────────────────────────────────────────────────────┐
│ (1) Capa datos: kanban.db                                    │
│     - tabla task_events(id, task_id, kind, payload, ts)     │
│     - kinds: created, claimed, spawned, completed, blocked,  │
│              gave_up, crashed, timed_out, heartbeat, etc.   │
│     - tabla tasks(status, tenant, consecutive_failures)      │
└─────────────────────────────────────────────────────────────┘
                              ▲
                              │ SELECT id, kind, status, tenant
                              │ WHERE id > seen_id
                              │   AND created_at > now-7d
┌─────────────────────────────────────────────────────────────┐
│ (2) Capa watcher: enjambre-event-bus.py                    │
│     - script-backed (sin LLM, sin tokens)                   │
│     - tick(): procesa 500 eventos o hasta vaciar            │
│     - watch(): loop infinito, intervalo 60-120s              │
│     - idempotencia: seen_id en                              │
│       ~/.hermes/state/event-bus-seen-id                     │
│     - exit 0 siempre; nunca falla silenciosa                │
│     - log a ~/.hermes/state/event-bus.log                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              │ subproceso: python3 handler.py --trigger=<kind>
                              │ (handler decide solo qué hacer desde DB)
┌─────────────────────────────────────────────────────────────┐
│ (3) Capa handlers: ~/.hermes/handlers/on_*.py               │
│     - stand-alone (leen DB, deciden acción)                 │
│     - exit code semantics:                                  │
│         0 = acted (algo que reportar)                       │
│         1 = silent skip (nada que hacer)                    │
│         2+ = real error                                     │
│     - dedup interno por handler (HANDLED_FILE en /tmp)      │
│     - notificación por Telegram vía `hermes send`           │
└─────────────────────────────────────────────────────────────┘
                              ▲
                              │ cron no_agent=True
                              │ deliver=local o telegram
┌─────────────────────────────────────────────────────────────┐
│ (4) Trigger: cron job                                       │
│     hermes cron create "*/2 * * * *"                        │
│       --name enjambre-event-bus                             │
│       --script enjambre-event-bus.py tick                   │
│       --no-agent --deliver local                            │
└─────────────────────────────────────────────────────────────┘
```

## Por qué script-backed y no LLM-driven

**Problema resuelto** (incidente 2026-06-22 20:59 → 23-Jun 04:00, 47 mensajes spam):
- Cron LLM truncaba su output por max_tokens justo después de `[SILENT` (sin `]`)
- Matcher en `cron/scheduler.py:2098` buscaba `[SILENT]` literal, fallaba, entregaba igual
- 47 mensajes en 7h al usuario, 57% truncados

**Solución script-backed**:
- El script decide exit 0/1/2+ con datos verificables
- El agente LLM solo redacta si exit 0 (opcional, ver entrega)
- Cero tokens consumidos por el watcher → truncamiento imposible
- Cero spam: exit 1 = silencio, exit 0 = solo entonces delivery

## Receta para cablear un handler nuevo (5 pasos)

```bash
# 1. Crear el handler como script stand-alone en ~/.hermes/handlers/on_NUEVO.py
#    - argparse: --trigger=<kind> [--dry-run]
#    - lee kanban.db y decide acción
#    - exit 0 si acted, 1 si nada, 2+ si error
write_file ~/.hermes/handlers/on_NUEVO.py

# 2. Registrar el handler en el watcher (enjambre-event-bus.py):
#    - si dispara por evento: añadir a _dispatch_event(ev)
#    - si dispara por condición (idle, memory, etc): función _check_X()
patch ~/.hermes/scripts/enjambre-event-bus.py

# 3. Test E2E del handler aislado:
echo "0" > ~/.hermes/state/event-bus-seen-id   # reset
python3 ~/.hermes/handlers/on_NUEVO.py --trigger=completed
# exit 0 esperado si hay caso; 1 si no

# 4. Test E2E del bus completo:
python3 ~/.hermes/scripts/enjambre-event-bus.py tick
# verificar log en ~/.hermes/state/event-bus.log

# 5. Crear cron script-backed (si no existe ya):
hermes cron create "*/2 * * * *" \
  --name enjambre-event-bus \
  --script enjambre-event-bus.py tick \
  --no-agent --deliver local
```

## Receta para diagnosticar handler que no se dispara

```bash
# 1. ¿El handler existe y corre?
python3 ~/.hermes/handlers/on_X.py --trigger=completed
echo "exit: $?"

# 2. ¿El bus lo llama alguna vez?
grep "on_X" ~/.hermes/state/event-bus.log | tail -10

# 3. ¿El bus está corriendo?
ps aux | grep enjambre-event-bus | grep -v grep

# 4. ¿El cron está activo?
hermes cron list 2>/dev/null | grep enjambre-event-bus

# 5. ¿Hay eventos en el rango?
sqlite3 ~/.hermes/kanban.db "
SELECT COUNT(*) FROM task_events
WHERE id > $(cat ~/.hermes/state/event-bus-seen-id 2>/dev/null || echo 0)
  AND kind NOT IN ('heartbeat','commented','linked','claim_rejected');
"
```

## Filtros canónicos por handler (los 4 actuales)

| Handler | Trigger (kind/condición) | Filtros adicionales | Acción |
|---|---|---|---|
| `on_sprint_closed` | `completed` | `status='done' AND tenant IN TRACKED` | Notifica cierre con resumen a Telegram; dedup por sprint_id |
| `on_card_stuck` | `blocked` \| `gave_up` \| `crashed` | `consecutive_failures >= 2` | Aplica R-2 si código verificado; escala si no |
| `on_dispatcher_idle` | check de tiempo | last event >2h, tasks activas >0, circuit breaker 24h | Notifica al usuario UNA vez por día |
| `on_memory_pressure` | check de tamaño | kanban.db > 8MB | Sugiere archivado (Nivel 2) |

## Salidas del bus (exit code semantics)

| Exit | Significado | Acción del cron |
|---|---|---|
| 0 | handler acted → algo que reportar | delivery (telegram o local) |
| 1 | handler silent skip → nada | silencio, sin delivery |
| 2+ | handler falló | delivery como error alert |

**Implicación clave**: el bus **nunca debe fallar silencioso**. Si un handler crashea, el `subprocess.run` lo captura como `exit != 0` y se loguea como `FAIL` en `event-bus.log`. Si el bus entero crashea, el cron no entrega (modo `no_agent`).

## Bootstrap del seen_id (primera vez)

El primer arranque del bus **no debe reprocesar 5000 eventos arqueológicos**. El `_read_seen_id()` hace bootstrap automático: si el archivo no existe, calcula `min(id) WHERE created_at >= now-7d` y arranca desde ahí.

Para forzar reset completo (testing):
```bash
echo "0" > ~/.hermes/state/event-bus-seen-id
> ~/.hermes/state/event-bus.log
python3 ~/.hermes/scripts/enjambre-event-bus.py tick
```

## Métricas operativas (qué mirar en el log)

```bash
# Total eventos procesados en la última hora
grep -c "Procesando" ~/.hermes/state/event-bus.log | tail -1

# Handlers que FIRED (exit 0) en la última hora
grep -c "FIRED" ~/.hermes/state/event-bus.log | tail -1

# Handlers que SKIP (exit 1) vs FAIL (exit 2+)
grep -c "skip" ~/.hermes/state/event-bus.log
grep -c "FAIL" ~/.hermes/state/event-bus.log

# Last seen_id (qué tan al día estamos)
cat ~/.hermes/state/event-bus-seen-id
```

## Anti-patrones

- ❌ Hacer el handler recibir payload por stdin desde el bus. El handler debe ser stand-alone y leer de DB.
- ❌ Trust `hermes send telegram` para "verificar que llegó". El handler decide por exit code, no por el output del send.
- ❌ Crear un cron LLM para vigilar el bus. El bus mismo es script-backed y solo necesita el cron `*/2 * * * *`.
- ❌ Olvidar el dedup interno del handler. Si el handler notifica por Telegram sin dedup, va a spamear.
- ❌ Asumir que `task_events` está ordenado por id. **Sí lo está** (autoincrement), pero filtrá por `created_at` si querés procesar por orden temporal.

## Plantilla de handler (template)

Copiar y modificar:

```python
#!/usr/bin/env python3
"""
on_NUEVO.py — Handler para <caso de uso>

Lee task_events buscando <condición>, aplica <acción>.

Exit codes (script-backed convention):
  0 = acted (algo que reportar)
  1 = silent skip (nada que hacer)
  2+ = real error
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

KANBAN_DB = Path.home() / ".hermes" / "kanban.db"
HANDLED_FILE = Path("/tmp/handler-NUEVO-handled.json")


def load_handled() -> set:
    if HANDLED_FILE.exists():
        try:
            return set(json.loads(HANDLED_FILE.read_text()).get("ids", []))
        except Exception:
            return set()
    return set()


def save_handled(ids: set) -> None:
    HANDLED_FILE.write_text(json.dumps({
        "ids": list(ids),
        "updated_at": int(__import__("time").time()),
    }))


def find_candidates() -> list[dict]:
    """Lee kanban.db y devuelve candidatos a actuar."""
    conn = sqlite3.connect(str(KANBAN_DB))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    # TODO: tu query aquí
    cur.execute("SELECT id, title, status FROM tasks WHERE <tu condición>")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def act(candidate: dict) -> None:
    """Aplica la acción. Notifica a Telegram si corresponde."""
    # TODO: tu lógica aquí
    msg = f"🔔 Acción sobre {candidate['id']}: {candidate['title']}"
    subprocess.run(
        ["hermes", "send", "telegram", msg],
        capture_output=True, timeout=30,
    )


def main() -> int:
    candidates = find_candidates()
    if not candidates:
        return 1
    handled = load_handled()
    new_acts = [c for c in candidates if c["id"] not in handled]
    if not new_acts:
        return 1
    for c in new_acts:
        act(c)
        handled.add(c["id"])
    save_handled(handled)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## Referencias cruzadas

- **`meta-orquestador-v2`** (`~/.hermes/skills/devops/meta-orquestador-v2/SKILL.md`): manual canónico del enjambre. Sección "Los 4 handlers idempotentes" lista los handlers actuales.
- **`enjambre-autogestion`** (`~/.hermes/skills/devops/enjambre-autogestion/SKILL.md`): umbrella operativa. Contiene los 7 cron jobs auto-curativos y la justificación de por qué script-backed > LLM-driven.
- **`agent-discipline`** (`~/.hermes/skills/devops/agent-discipline/SKILL.md`): reglas R1-R38. Especialmente R33 (3 capas de verificación antes de declarar GO) y R35 (audit user sin 2FA).
- **`hermes-agent`** (skill bundled): documentación oficial de `hermes cron create` con `--no-agent` y `--script`. Documenta la diferencia entre LLM-driven y script-backed.

## Changelog

- **1.0.0 (2026-06-23)**: versión inicial. Crea el patrón tras el sprint `skills-migration-2026-06-23` que cableó los 4 primeros handlers vía `enjambre-event-bus.py` (cron `9e328242c794`, cada 2min, script-backed, no-agent).
