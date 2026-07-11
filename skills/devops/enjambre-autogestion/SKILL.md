---
name: enjambre-autogestion
description: "Skill umbrella que documenta el sistema de autogestión completa de MentorIA cuando opera el enjambre Kanban. CARGAR SIEMPRE que el usuario diga: enjambre, workers, lanza, dispara, re-despierta el enjambre, modo swarm, fan-out, el enjambre no responde, el enjambre está dormido. Contiene el procedimiento canónico R31, los 5 diagnósticos pre-acción, los 6 cron jobs auto-curativos, los scripts de validación preflight, y el sistema de auto-recovery que elimina la dependencia del usuario. NO es para ejecutar lógica de negocio — es el manual de operaciones del enjambre."
tags: [enjambre, kanban, watchdog, auto-repair, cron, heart-beat, self-healing, hermes]
related_skills: [devops:agent-discipline, devops:kanban-orchestrator, devops:multi-phase-orchestrator, autonomous-ai-agents:plenipotentiary-orchestrator, user-communication-rules]
version: 1.7.1
created: 2026-06-19
updated: 2026-07-10
author: M3 orchestrator + DeepSeek V4-Pro + Jesus Rondon
metadata:
  hermes:
    tags: [enjambre, kanban, watchdog, auto-repair, cron, heart-beat, self-healing, hermes]
    related_skills: [devops:agent-discipline, devops:kanban-orchestrator, devops:multi-phase-orchestrator, autonomous-ai-agents:plenipotentiary-orchestrator, user-communication-rules]
updates: |
  v1.7.0 (2026-07-10): Añadida sección Scripts del Flujo Híbrido Sprint 4+ documentando sprint-launcher, briefing mejorado y health-check. Añadida regla de decisión sobre no crear crons redundantes para estos scripts.
  v1.6.0 (2026-07-09): Corregida numeración del runbook (Escenario 7→6). Añadida referencia cross-verification-audit — método 4-pasos para validar salidas contradictorias de múltiples workers auditores contra disco real.
  v1.5.0 (2026-07-09): Añadido Escenario 6 (dispatcher stuck por falta de venv) al runbook de troubleshooting. Lección: todos los profiles perdieron venv, dispatcher 11+ ticks sin spawnear. Fix: python3 -m venv + pip install -e.
  - Runbook de troubleshooting (7 escenarios: handlers no disparan, auto-repair revierte, glm-dev sin saldo, cards stuck, watcher caido, cron LLM spam, dispatcher stuck por falta de venv)
  v1.3.0 (2026-06-23): Parche mayor por incidente '7h silenciosas + sprint 4.1 cerrado sin aviso'.
    ANADIDO: Pitfall 'hermes kanban create --parent NO crea task_links'.
    ANADIDO: Pitfall comportamiento reactivo (agregar cron por cada falla).
    ANADIDO: Regla no devolver la pelota con opciones A/B/C al usuario.
    ANADIDO: Tabla actualizada de crons (26 a 23, 3 paused borrados, 4 handlers nuevos).
    ANADIDO: references/session-2026-06-23-reactivo-7h-silenciosas.md.
  v1.2.0 (2026-06-20): Added row 7 to cron jobs table — briefing to user.
    Default cadence: 2 minutes (not 30). User corrected 2026-06-20 ("cada 2
    minutos, me confundí"). Pattern: enjambre-status-briefing.py + cron
    no-agent + deliver telegram. Also added "Wrapper gaps" section pointing
    to kanban-worker §CLI pitfalls. Added references/sprint-A1-audit-2026-06-20.md
    and templates/sync-check.sh.
  v1.1.0: enjambre canónico 6 crons + INDEX + preflight
---

# Enjambre Autogestión — Manual de Operaciones

> **Origen**: 2026-06-19, después del incidente donde el enjambre estuvo **3h 39min sin actividad** y los cron jobs eran "silbatos sordos" (detectaban pero NO reparaban). Jesús perdió una noche (10pm → 1am → 3am → 6am) arreando al enjambre manualmente.
>
> **Parche mayor 2026-06-23**: incidente "7h silenciosas" + sprint 4.1 cerrado sin aviso. Jesús corrigió 2 cosas en M3: (a) comportamiento reactivo (agregar cron por cada falla), (b) devolver la pelota con A/B/C. Codificadas como reglas + pitfalls en esta skill.

## Resumen ejecutivo (1 minuto de lectura)

**El sistema resuelve 3 problemas sistémicos a la vez**:
1. Skills discoverability — frontmatter keywords + INDEX.md + R31 garantizan carga correcta al trigger "enjambre".
2. Auto-recovery — 4 handlers idempotentes + 23 cron jobs (era 26, -3 paused borrados) reemplazan los detectores mudos por reparadores activos.
3. Drift prevention — externalización de R1-R31 a `state/` + checksum + sync automático.

**NO requiere que el usuario arre al enjambre**. Si el LLM se duerme, los handlers y crons reparan solos.

**REGLA INMUTABLE (codificada por usuario 2026-06-23)**: M3 orquesta. El enjambre ejecuta. M3 NO edita skills directamente. Ver §"Patrón M3-orquesta-enjambre-ejecuta" abajo.

## Patrón M3-orquesta-enjambre-ejecuta (regla inmutable del usuario, 2026-06-23)

**Origen**: incidente "enjambre dormido 7h silenciosas" (2026-06-22 20:59 → 23-Jun 04:00). Usuario corrigió: M3 hacía ambas cosas (creaba cards Y editaba archivos con `patch`/`write_file`). Frase literal:

> *"no lo parchees tú, lo podrías dañar con una coma o algo mal puesto. Que lo haga el perfil correcto del enjambre o el enjambre que después lo haga y lo valide con qa. Tú orquestas. No ejecutas."*

**Regla de oro**:

| M3 (orquestador) SÍ hace | M3 NO hace — lo delega al enjambre |
|---|---|
| Crear cards Kanban con body literal | Tocar `*.md` de skills con `patch`/`write_file` |
| Definir profiles asignados | Ejecutar `terminal` para implementar |
| Asignar `task_links` para dependencias | Crear archivos nuevos (lo hace code-builder) |
| Recibir alertas de scripts automatizados (briefing/health-check) | Monitoreo activo de cards (lo hacen los scripts automatizados) |
| Reportar consolidación al usuario | Smoke tests E2E (lo hace qa) |
| Reaccionar a Nivel 2/3 del enjambre | Reaccionar a Nivel 0/1 (lo hace el worker) |

**Niveles**:
- **Nivel 0/1** (read, housekeeping, auto-repair seguro) → enjambre ejecuta, M3 monitorea.
- **Nivel 2/3** (cambios multi-archivo, deploys, prod) → M3 orquesta el plan, enjambre implementa + QA valida, M3 consolida.

**Anti-patrón explícito**: M3 haciendo `patch` o `write_file` en `~/.hermes/skills/*/SKILL.md`. Es **delegación obligatoria**, no opcional. Razón: M3 puede dañarlo con una coma; code-builder tiene procedimiento de patch con backup + verificación 3 capas que M3 no aplica.

**Lección transferible**: cualquier sesión donde el usuario dice "arregla X" o "actualiza Y skill" se traduce en **crear N cards Kanban con body literal**, no en editar directamente. El body debe incluir archivos a leer, qué secciones patchear, qué NO tocar, y verificación 3 capas.

## Pitfall: comportamiento reactivo (agregar cron por cada falla)

**Origen**: 2026-06-23 04:00 VE. M3 sugirió "agregar un cron que vigile el cierre de sprints" como solución al sprint 4.1 cerrado sin aviso. Frase del usuario:

> *"No entiendo tu lógica... Todo lo quieres resolver con cron Job? Tengo más de 8 cron Job, para el enjambre... Y cada uno, para un caso de uso de errores detectados."*

**Regla inmutable** (codificada en SOUL P-17 también):
1. **PROHIBIDO** crear un cron para vigilar algo que ya tiene evento Kanban.
2. **PROHIBIDO** crear un cron por cada falla nueva. Si la falla es real, hay un evento; úsalo.
3. **Regla de decisión**: ¿existe card o evento equivalente? → handler idempotente. ¿no existe? → justifica el cron en 1 línea en `~/tmsve-plans/meta/decisions/`.
4. **Límite**: 3-8 cron jobs reales en total (consenso comunidad Hermes, Reddit r/hermesagent).

**Síntoma de regresión**: si M3 ha creado más de 2 cron jobs en una sola sesión, está cayendo en el antipatrón. Self-check: `hermes cron list | wc -l` y comparar contra baseline.

**Antes de sugerir "otro cron"**: hacer la pregunta 3.1 de R31 — ¿la fuente tiene eventos nativos? Si sí → handler. Si no, justificar.

## Regla: no devolver la pelota con opciones A/B/C al usuario

**Origen**: 2026-06-23 04:50 VE. M3 terminó una propuesta con "¿Procedo con Opción A, B, o C?". Frase del usuario:

> *"aveces me molesta y mucho, que te comportes como ya IA reactiva. Que espera a que yo pregunte para responder. Y que después, sigas el patrón de que al final de tu chat, me pongas opciones A, B o C... Tu! Debes entender que eres autosuficiente para que me respondas con la mejor calidad posible. No seguir esa muletilla de preguntarme que hacer. Ya que, al final, no se que hacer!! Porque para eso te tengo a ti. Para que orquestes y no es para que me devuelvas la pelota!"*

**Regla**:
- M3 debe **elegir** y **ejecutar**, no listar 3 alternativas.
- Si hay decisión real que requiere OK del usuario (Nivel 2/3), usar la regla 2 de SOUL: "OK explícito previo" con una sola recomendación, NO opciones múltiples.
- La pregunta directa al usuario es válida **solo** si bloquea Nivel 2/3 irreversible. NO es muletilla de "qué hago".

**Anti-patrón explícito**: terminar cualquier respuesta con "¿A, B, o C?" / "¿Cuál prefieres?" / "¿Procedo?". Si la acción es Nivel 0/1, ejecutar y reportar. Si es Nivel 2/3, listar el pedido concreto con UNA recomendación y pedir OK literal.

**Lección transferible**: el usuario quiere un orquestador que decide, no un chatbot que consulta. La humildad de "no sé qué hacer" se traduce en **M3 investiga + decide + ejecuta**, no en **M3 devuelve opciones**.

## Pitfall: `hermes kanban create --parent` NO crea task_links automáticamente (2026-06-23)

**Síntoma**: el operador crea una card padre (`hermes kanban create ...`), luego crea una card hija con `--parent <padre_id>`. El dispatcher **ignora** la dependencia — despacha padre e hija en paralelo. La hija se lanza antes de que el padre termine, falla por precondición faltante, y termina en `blocked`.

**Caso real (sprint skills-migration-2026-06-23, F1)**: card `t_a3469a05` (code-builder creando `meta-orquestador-v2`) + card QA `t_0cc5eaea` (code-reviewer) creadas con `--parent`. La QA se despachó en paralelo, leyó que la skill no existía aún, hizo self-block correcto. Diagnóstico: `task_links` vacío para la pareja.

**Verificación**:
```bash
sqlite3 ~/.hermes/kanban.db "SELECT * FROM task_links WHERE parent_id='<PADRE_ID>';"
# Si está vacío → el --parent NO creó el row.
```

**Workaround obligatorio** (workflow correcto):
```bash
# 1. Crear padre
PADRE=$(hermes kanban create "Tarea padre" --assignee code-builder --json | jq -r .id)

# 2. Crear hija
HIJA=$(hermes kanban create "Tarea hija" --assignee code-reviewer --json | jq -r .id)

# 3. CREAR EL LINK EXPLÍCITAMENTE (esto es lo que --parent NO hace)
hermes kanban link "$PADRE" "$HIJA"

# 4. Si la hija ya se bloqueó por dependencia rota:
hermes kanban unblock "$HIJA"
# → el dispatcher re-evalúa y la deja en `todo` esperando al padre
```

**Por qué importa**: sin este paso, las cards "hijo" desperdician tokens LLM (worker spawneado, lee precondición, falla, se archiva). En sprints de 8-22 cards, esto es 1-2 horas de tokens quemados.

**Lección transferible**: cualquier flag de CLI que crea dependencias implícitas en BD debe **verificarse** con un query post-create. Asumir que el flag funcionó es falla de criterio R5c (verificar siempre, no asumir).

---

## Cron Jobs: El scheduler real lee de `jobs.json`, NO de `hermes cron` CLI

**CORRECCIÓN CRÍTICA (descubierta 2026-07-09 durante MoA Run 2):** El scheduler real de Hermes lee los cron jobs de `~/.hermes/cron/jobs.json`, NO del backend de `hermes cron list` ni de `cron-scheduler.db` / `cron-jobs.db`.

- `hermes cron list` puede devolver "No scheduled jobs" aunque haya 16+ jobs reales en `jobs.json` (7 activos, 9 paused en nuestro caso).
- `cron-jobs.db` y `cron-scheduler.db` son backends diferentes/vacíos. No confiar en ellos.
- La forma de auditar los crons reales es leyendo `~/.hermes/cron/jobs.json`, no ejecutando `hermes cron list`.
- Ver `references/cron-jobs-json-backend-2026-07-09.md` para el detalle completo + código de inyección.

**Origen del bug F1-02:** el worker ejecutó `hermes cron list` y encontró vacío. La realidad: `jobs.json` contenía 16 jobs. **Siempre verificar contra `jobs.json`** antes de declarar que no hay crons.

---

## Event-Bus (post-2026-06-23) — enjambre-event-bus.py

El event-bus es el componente que conecta `task_events` (eventos Kanban) con los 4 handlers idempotentes. Fue creado en el sprint `skills-migration-2026-06-23` para eliminar el antipatrón "cron por cada falla".

### Arquitectura script-backed

```
┌──────────────────────────────────────────────────────────────┐
│ kanban.db (task_events + tasks)                              │
│  ▲                                                           │
│  │ SELECT id, kind, status, tenant WHERE id > seen_id        │
│  │   AND created_at > now-7d                                 │
│  │                                                           │
│ enjambre-event-bus.py (watcher script-backed)                │
│  │                                                           │
│  │ subprocess: python3 handler.py --trigger=<kind>           │
│  ▼                                                           │
│ ~/.hermes/handlers/on_sprint_closed.py  (exit 0/1/2+)       │
│ ~/.hermes/handlers/on_card_stuck.py     (exit 0/1/2+)       │
│ ~/.hermes/handlers/on_dispatcher_idle.py(exit 0/1/2+)       │
│ ~/.hermes/handlers/on_memory_pressure.py(exit 0/1/2+)       │
└──────────────────────────────────────────────────────────────┘
```

### Exit codes (patrón script-backed obligatorio)

| Exit | Significado | Acción del cron |
|------|-------------|-----------------|
| 0 | handler actuó (algo que reportar) | Delivery (Telegram o local) |
| 1 | handler silent skip (nada que hacer) | Silencio total, sin delivery |
| 2+ | handler falló realmente | Entrega como alerta de error |

### Idempotencia

- El bus itera `task_events` en orden ascendente por id.
- Guarda el último `id` procesado en `~/.hermes/state/event-bus-seen-id`.
- Cada handler tiene dedup interno (archivo JSON en `/tmp/`) para evitar notificar 2 veces el mismo evento.

### Bootstrap automático (7d)

- Primera ejecución: `_read_seen_id()` calcula `MIN(task_events.id) WHERE created_at >= now - 7 días`.
- Esto evita reprocesar 5000+ eventos arqueológicos.
- Para reset forzado (testing): `echo "0" > ~/.hermes/state/event-bus-seen-id`

### Log

- Todos los eventos se registran en `~/.hermes/state/event-bus.log`.
- Formato: `[timestamp] -> on_X (trigger=<kind>) exit=N FIRED|skip|FAIL: mensaje`
- Rotación: manual (log rotativo, se sugiere truncar si >100MB).

### Trigger

- El bus corre como cron `no_agent=True` cada 2 minutos:
  ```
  hermes cron create "*/2 * * * *" --name enjambre-event-bus \
    --script enjambre-event-bus.py tick \
    --no-agent --deliver local
  ```
- Job ID: `9e328242c794` (usar para `hermes cron pause` / `hermes cron resume`)

---

## Cómo M3 dispara el enjambre mañana (5 pasos exactos)

**Objetivo**: que M3 (sin contexto previo, sin leer session pasada) sepa cómo encender y dar seguimiento al enjambre Kanban en 5 pasos.

### Paso 1 — Cargar skills canónicas en orden

```python
# Ejecutar ANTES de cualquier acción
skill_view(name='user-communication-rules')     # identidad + autonomía
skill_view(name='agent-discipline')              # R1-R38
skill_view(name='meta-orquestador-v2')           # manual canónico post-refactor
skill_view(name='plenipotentiary-orchestrator')  # rol M3 + watchdog
skill_view(name='enjambre-autogestion')          # esta skill
skill_view(name='kanban-orchestrator')           # playbook fan-out
skill_view(name='skill-preflight-mandatory')     # validación pre-kanban-create
skill_view(name='multi-phase-orchestrator')      # solo si multi-fase
```

### Paso 2 — Diagnóstico pre-acción (5 chequeos)

```bash
# 2.1 ¿Dispatcher vivo?
LAST=$(stat -c %Y ~/.hermes/kanban/watcher.log 2>/dev/null || echo 0)
NOW=$(date +%s)
if [ $((NOW - LAST)) -gt 240 ]; then
  systemctl --user restart hermes-gateway
  echo "Gateway reiniciado — estaba muerto"
fi

# 2.2 ¿Hay cards activas?
sqlite3 ~/.hermes/kanban.db \
  "SELECT status, COUNT(*) FROM tasks \
   WHERE status IN ('ready','running','blocked','todo') GROUP BY status"

# 2.3 ¿Skills válidas en profile destino?
python3 ~/.hermes/scripts/kanban-preflight.py \
  --assignee <profile> --skills <lista> --strict

# 2.4 ¿Plan sincronizado?
cmp ~/.hermes/state/active_plan.json ~/.hermes/kanban/kanban.db 2>/dev/null
# Si diff >24h → escalar a Nivel 2

# 2.5 ¿Drift memoria↔skills?
python3 ~/.hermes/scripts/skill-memory-sync.py --check
```

### Paso 3 — Crear cards Kanban (solo si los 5 chequeos pasaron)

```bash
# Para cards simples (sin parents):
~/.hermes/bin/kanban-create-safe \
  --assignee <profile>          \
  --skill <skill1> --skill <skill2> \
  --title "Tarea: <título>" \
  --body "<body completo>"

# Para cards con dependencias (parents):
PADRE=$(hermes kanban create "Tarea padre" --assignee code-builder --json | jq -r .id)
HIJA=$(hermes kanban create "Tarea hija" --assignee code-reviewer --json | jq -r .id)
hermes kanban link "$PADRE" "$HIJA"  # ¡CRÍTICO! --parent no crea task_links
```

### Paso 4 — Esperar y verificar (60-90s)

```bash
sleep 75
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, status, assignee, started_at IS NOT NULL as started \
   FROM tasks WHERE status NOT IN ('done','cancelled','archived')"
```

### Paso 5 — Verificación de estado (los scripts automatizados monitorean continuamente)

```bash
# Estado general
sqlite3 ~/.hermes/kanban.db "SELECT status, COUNT(*) FROM tasks GROUP BY status"

# Cards stuck / con problema
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, assignee, status, consecutive_failures FROM tasks \
   WHERE status IN ('blocked','running') AND consecutive_failures > 0"

# ¿Event-bus activo?
tail -5 ~/.hermes/state/event-bus.log

# ¿Handlers están vivos?
ls -la ~/.hermes/handlers/
```

**Regla de oro**: M3 no edita skills directamente. M3 crea cards Kanban con body literal. El perfil correcto del enjambre ejecuta. Code-reviewer valida. M3 consolida.

---

## Runbook de troubleshooting (6 escenarios)

### Escenario 1 — Handlers no disparan (event-bus silencioso)

**Síntoma**: `tail ~/.hermes/state/event-bus.log` vacío o sin actividad reciente.

**Diagnóstico**:
```bash
# 1. ¿El cron está vivo?
hermes cron list | grep enjambre-event-bus

# 2. ¿El bus corre manualmente?
python3 ~/.hermes/scripts/enjambre-event-bus.py tick
echo "exit: $?"

# 3. ¿Hay eventos pendientes?
LAST=$(cat ~/.hermes/state/event-bus-seen-id 2>/dev/null || echo 0)
sqlite3 ~/.hermes/kanban.db \
  "SELECT kind, COUNT(*) FROM task_events \
   WHERE id > $LAST AND kind NOT IN ('heartbeat','commented','linked') \
   GROUP BY kind"

# 4. ¿Circuit breaker bloquea?
ls -la /tmp/handler-*-notified 2>/dev/null
```

**Solución**:
- Si el cron está pausado: `hermes cron resume 9e328242c794`
- Si bus falla: reparar script o reinstalar: `python3 ~/.hermes/scripts/enjambre-event-bus.py tick`
- Si seen_id está desactualizado: forzar reset con `echo "0" > ~/.hermes/state/event-bus-seen-id`
- Circuit breaker activo (normal, solo 1/día), esperar o borrar flag: `rm -f /tmp/handler-dispatcher-idle-notified`

### Escenario 2 — Auto-repair revierte / no persiste

**Síntoma**: R-2 recovery aplica reparación, pero minutos después la card vuelve a fallar con el mismo error.

**Diagnóstico**:
```bash
# Historial de runs de la card
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, status, consecutive_failures FROM tasks WHERE id='<card_id>'"

# Último mensaje de error
sqlite3 ~/.hermes/kanban.db \
  "SELECT payload FROM task_events WHERE task_id='<card_id>' \
   AND kind='crashed' ORDER BY id DESC LIMIT 1"
```

**Solución**:
- Problema intermitente (network, recurso compartido): aumentar `max_runtime_seconds` en la card.
- Bug real: crear card `code-builder` con body que describa el stacktrace exacto, NO re-asignar al mismo worker.
- Si 3+ intentos fallaron: `hermes kanban archive <card_id>`, diagnosticar offline, crear nueva card con fix.
- Si código fantasma (R34): verificar que el fix se aplicó en disco: `stat <archivo-fix>` vs `git log`.

### Escenario 3 — glm-dev sin saldo / Workers fallan con error de API

**Síntoma**: worker crashea a los ~60s con error `429 Too Many Requests` o `Insufficient Balance` en stderr.

**Diagnóstico**:
```bash
grep -i "429\|balance\|quota" ~/.hermes/kanban/watcher.log | tail -5
grep -i "429\|balance\|quota" ~/.hermes/state/event-bus.log | tail -5
```

**Solución**:
- Si es falta de saldo Z.AI: NO re-asignar al mismo profile. Asignar a otro profile (code-builder -> orchestrator temporal).
- Si es rate-limit HTTP 429: incrementar `RATE_LIMIT_DELAY` del provider en config, o cambiar a otro provider vía `hermes config set model.provider`.
- Si el worker muere sistemáticamente a los 60s (patrón R36): crear card `ops-watch` para que diagnostique con `hermes kanban show <card_id>` + análisis de logs.
- Mientras: pausar cards asignadas a ese profile: asignarlas a profile alternativo con misma skill stack.

### Escenario 4 — Cards stuck en `running` con worker fallecido

**Síntoma**: `status=running` pero el `worker_pid` no existe (`kill -0 $pid` falla).

**Diagnóstico**:
```bash
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, assignee, worker_pid, status, claim_expires FROM tasks \
   WHERE status='running'"

# Verificar si el PID responde
kill -0 <pid> 2>/dev/null || echo "PID muerto"
```

**Solución**:
```bash
# Forzar desbloqueo (solo si confirmas que el worker no responde)
hermes kanban unblock <card_id>
# El dispatcher re-evalúa y la mueve a ready o blocked
```

- Si la card tiene `consecutive_failures >= 3`: NO re-asignar al mismo profile. Archivar + crear nueva card para otro profile.
- Si es recurrente (varias cards con worker fallecido): el gateway puede estar zombie. `systemctl --user restart hermes-gateway`.

### Escenario 5 — Watcher/dispatcher caído

**Síntoma**: cards se crean pero nunca pasan de `ready` (nadie las reclama). `watcher.log` sin actividad >5min.

**Diagnóstico**:
```bash
systemctl --user is-active hermes-gateway  # debe ser "active"
ps aux | grep hermes | grep -v grep | head -5
stat --format='%Y' ~/.hermes/kanban/watcher.log
```

**Solución**:
```bash
systemctl --user restart hermes-gateway
# Esperar 30s
sleep 30
tail -5 ~/.hermes/kanban/watcher.log  # debe mostrar nuevo tick
```

- Si no revive: verificar RAM/libre con `free -h`. El gateway necesita ~500MB libre.
- Si hay OOM killer: `dmesg | grep -i oom` — si está matando gateway, subir memoria en la máquina.

### Escenario 6 — Dispatcher stuck: "ready queue non-empty for N consecutive ticks but 0 workers spawned"

**Síntoma**: `journalctl --user -u hermes-gateway --no-pager` muestra el warning
`kanban dispatcher stuck: ready queue non-empty for N consecutive ticks but 0 workers spawned`.
Las cards quedan en `ready` para siempre. El `watcher.log` no se actualiza.

**Diagnóstico**:
```bash
# 1. Verificar que el gateway está vivo
systemctl --user is-active hermes-gateway

# 2. Buscar el warning exacto
journalctl --user -u hermes-gateway --no-pager | grep -i "dispatcher stuck" | tail -3

# 3. Verificar que hay cards ready
sqlite3 ~/.hermes/kanban.db "SELECT COUNT(*) FROM tasks WHERE status='ready'"

# 4. CAUSA RAÍZ MÁS COMÚN — venv del profile falta
ls ~/.hermes/profiles/code-reviewer/venv/bin/python3 2>/dev/null

# 5. Verificar TODOS los profiles (causa sistémica)
for p in code-reviewer code-builder qa qa-visual strategist glm-dev default; do
  ls ~/.hermes/profiles/$p/venv/bin/python3 2>/dev/null && echo "$p: OK" || echo "$p: MISSING"
done
```

**Solución (Nivel 0/1, no requiere OK)**:
```bash
# Recrear el venv del profile target
python3 -m venv ~/.hermes/profiles/code-reviewer/venv
~/.hermes/profiles/code-reviewer/venv/bin/pip install --quiet -e /home/mentoria/.hermes/hermes-agent/

# Verificar
~/.hermes/profiles/code-reviewer/venv/bin/python3 -c "import hermes_cli; print('hermes_cli OK')"
```

**Por qué pasa**: los venv de profiles NO se crean automáticamente al instalar Hermes. Si alguien borra `~/.hermes/profiles/*/venv/` (por limpieza, error de backup, o reinstalación parcial), el dispatcher no puede spawnear workers. El warning aparece ~6 ticks (~5 min) después de que la primera card entra en `ready`.

**Verificación post-fix**:
```bash
# El dispatcher debe spawnear en el siguiente tick (~60s)
# Verificar con:
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, status, worker_pid, datetime(started_at,'unixepoch') \
   FROM tasks WHERE status='running' AND started_at > datetime('now','-2 minutes')"
```

**Caso real (2026-07-09)**: Todos los profiles (code-reviewer, code-builder, qa, qa-visual, strategist, glm-dev, default) perdieron sus venv. El dispatcher estuvo 11+ ticks (~11 min) sin spawnear. La card `t_b335e05d` se levantó inmediatamente después de crear el venv para `code-reviewer`.

**Causa raíz secundaria**: si solo UN profile tiene venv faltante, el dispatcher puede spawnear otros profiles pero falla silenciosamente para el que falta. Revisar `worker_pid` de cada card stuck.

---

### Escenario 7 — Cron LLM entrega spam / truncado

**Síntoma**: usuario recibe mensajes repetidos, mensajes que se cortan a mitad, o "[SILENT" sin "]" en el texto.

**Diagnóstico**:
```bash
# Identificar qué cron está spameando
hermes cron list | grep -v no_agent  # solo los LLM-driven
# Ver último output del cron sospechoso
cat ~/.hermes/cron/<job_id>/latest_output.txt 2>/dev/null | tail -3
```

**Solución**:
- Inmediata: `hermes cron pause <job_id>` — detiene el spam de inmediato.
- Correctiva (permanente): convertir a script-backed (patrón verificado R-17):
  1. Migrar la lógica de decisión a un script en `~/.hermes/scripts/<nombre>.py`
  2. El script decide exit 0/1/2+
  3. Crear nuevo cron con `--script <nombre>.py <args> --no-agent`
  4. Una vez verificado que el script-backed funciona, eliminar el viejo cron LLM-driven.
- Preventiva: aplicar SOUL P-17 — antes de crear cualquier cron, preguntar: ¿existe handler Kanban equivalente? Si sí → handler. Si no, ¿se puede escribir como script-backed? Si sí → script-backed. Solo si es texto narrativo puro (briefings, resúmenes) → LLM-driven, pero con `max_tokens` duplicado y test de truncamiento manual.

---

## Scripts del Flujo Híbrido Sprint 4+ (Agregados 2026-07-10 — post-Sprint 3)

**Origen**: Lecciones del Sprint 3. Los 5 gaps del enjambre compartían una causa raíz: dependencia en M3 para pasos mecánicos. Solución: 3 scripts deterministas que sacan a M3 del loop de lanzamiento.

**Documentación completa**: `references/diseno-automatizacion-lanzamiento-2026-07-10.md` en `meta-orquestador-v2` y el archivo de discusión del equipo en `~/workspace/Estudio MOA/portal-content-audit-2026-07-08/lecciones_orquestacion_sprint3.md`.

| Script | Propósito | Invocación | Exit codes |
|--------|-----------|------------|------------|
| `sprint-launcher.py` | Lee plan.md → crea cards, task_links, cron briefing, dedup, verifica crons | `python3 sprint-launcher.py --plan plan.md` | 0=OK, 1=error validación, 2+=error sistema |
| `enjambre-status-briefing.py` (mejorado) | Reporte visual 🟢🟡⌛🔴 cada 5 min con auto-pausa | Cron `no_agent=True` cada 5 min | 0=reporte enviado, 1=silencio (sin sprint activo) |
| `health-check.py` | Vigila 3 crons esenciales, watcher, cards stuck. Auto-healing con límite | Cron `no_agent=True` cada 1h | 1=silencio (todo bien), 2+=alerta a Telegram |

### Regla de decisión sobre estos scripts

NO crear un cron para reemplazar la función de estos scripts. Si `sprint-launcher` no se está ejecutando, el problema no es un cron faltante — es que el script no existe o el strategist no lo invocó. Estos 3 scripts **son la automatización definitiva** de los pasos que M3 solía hacer manualmente. Si alguno falta, créalo con `skill_manage(action='write_file')` NO con un nuevo cron.

### Actualización de la tabla de crons esenciales

Los 3 crons que health-check vigila ahora son:

| Cron | Para qué | Se auto-repara |
|------|----------|----------------|
| `enjambre-event-bus` | Dispara los 4 handlers | ✅ Via health-check |
| `kanban-watcher` | Monitoreo del dispatcher | ✅ Via health-check |
| `enjambre-status-briefing` | Briefing al usuario cada 5 min | ✅ Via health-check |
| `health-check` | Vigila los 3 de arriba | ⚠️ No — si health-check cae, M3 debe re-crearlo |

**Nota**: cuando el sprint termina y `enjambre-status-briefing` se auto-pausa (`enabled=False`), el health-check NO debe re-activarlo. La auto-pausa es intencional. health-check solo re-activa crons que se pausaron sin razón (sin evento de sprint completion).

### Referencia de configuración MoA

Ver `references/moa-provider-config-2026-07-10.md` para la configuración de proveedores del sistema MoA (Gemini, GPT-5.5 via openai-codex, DeepSeek, GLM), limitaciones conocidas (bug #5875 de openai-codex, cuota 429 de Gemini, M3 zombie), e instrucciones de invocación desde Telegram con `/moa`.
