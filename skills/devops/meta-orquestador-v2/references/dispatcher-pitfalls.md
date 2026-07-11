# Dispatcher Pitfalls — Hermes Kanban (LECCIÓN 2026-06-23)

Bugs confirmados del dispatcher que cualquier card creation va a encontrar. NO son específicos de un sprint — son del comportamiento del dispatcher de Hermes Agent.

## Pitfall 1: `--parent` se IGNORA

**Síntoma**: `hermes kanban create --parent X` retorna success, la card se crea con id válido, pero el row en `task_links` NO se crea.

**Consecuencia**: el dispatcher despacha al hijo en paralelo con el padre, no espera. El hijo (típicamente QA) falla por precondición faltante y se auto-bloquea.

**Verificado E2E** en skills-migration-2026-06-23:
- card t_a3469a05 (padre, code-builder) + card t_0cc5eaea (hijo, code-reviewer)
- Ambas se despacharon en paralelo
- code-reviewer detectó precondición rota (skill meta-orquestador-v2 no existía aún)
- Se auto-bloqueó con comentario detallado explicando el problema

**Workaround obligatorio** (receta de 4 pasos):

```bash
# 1. Crear padre
hermes kanban create "Padre: X" \
  --assignee code-builder \
  --priority 2 \
  --tenant <tenant> \
  --skill agent-discipline \
  --skill kanban-worker \
  --body "<body_literal>" \
  --json | jq -r .id > /tmp/padre_id

# 2. Crear hijo
hermes kanban create "Hijo: QA de X" \
  --assignee code-reviewer \
  --priority 2 \
  --tenant <tenant> \
  --skill agent-discipline \
  --skill kanban-worker \
  --body "<body_literal>" \
  --json | jq -r .id > /tmp/hijo_id

# 3. Link explícito (CRÍTICO — sin esto no hay DAG)
hermes kanban link $(cat /tmp/padre_id) $(cat /tmp/hijo_id)

# 4. Si el hijo ya se bloqueó por precondición faltante:
hermes kanban unblock $(cat /tmp/hijo_id)
```

**Verificación post-create**:
```bash
sqlite3 ~/.hermes/kanban.db "SELECT * FROM task_links WHERE parent_id='<padre_id>' AND child_id='<hijo_id>';"
# Debe devolver 1 row
```

## Pitfall 2: `--assignee` es PREFERENCIA, no imposición

**Síntoma**: pasas `--assignee code-builder` pero el worker que ejecuta la card es `glm-dev` (u otro).

**Causa**: el dispatcher de Hermes tiene un router interno que reasigna según:
- Carga actual del profile (cuántas cards `running` tiene)
- Modelo del profile (DeepSeek vs GLM-5.2)
- Capacidades declaradas (skills disponibles en `~/.hermes/profiles/<assignee>/skills/`)
- Historial de éxito en tareas similares

**Verificado E2E**:
- card t_a3469a05 pidió `--assignee code-builder`
- dispatcher reasignó a `glm-dev` (4 API calls con glm-5.2, cache 97%)
- 0 crashes, 0 retries

**No es bug, es optimización**. GLM-5.2 es excelente para escribir skills/UI (es #1 mundial en Frontend Coding según benchmarks).

**Implicación operativa**:
- NO asumas que el `assignee` que pusiste es el que ejecuta
- Verifica con `kanban show <id>` después del spawn
- Si NECESITAS un profile específico, NO hay flag para forzarlo todavía (issue abierto en hermes-agent)

## Pitfall 3: No existe "join" en `task_links`

**Síntoma**: quieres crear una QA card que espere a que N cards paralelas estén done. El DAG de `task_links` solo soporta `parent → child` simple, no `N → 1`.

**Workaround** (verificado en skills-migration F2 con 8 patches + 1 QA):

```bash
# 1. Crear QA con status=blocked (no se despachará)
hermes kanban create "QA espera N hijos" \
  --assignee code-reviewer \
  --initial-status blocked \
  --tenant <tenant> \
  --body "<body_literal>"

# 2. Lanzar las N cards en paralelo (son independientes)
for i in 1..N; do
  hermes kanban create "Patch $i" --assignee code-builder ...
done

# 3. Monitorear hasta que las N estén done
while [ $(sqlite3 ~/.hermes/kanban.db "SELECT COUNT(*) FROM tasks WHERE id IN (...) AND status='done'") -lt N ]; do
  sleep 60
done

# 4. Unblock manual de la QA
hermes kanban unblock <qa_id>
```

**Limitación**: este patrón requiere polling manual. Para automatizarlo completamente, se necesita un handler que escuche `task_events` por `kind='completed'` y ejecute el unblock. Esa es exactamente la función de `on_sprint_closed.py` — pero solo escucha sprints completos, no N-cards arbitrarias.

## Pitfall 4: `code-reviewer` self-block es BUEN comportamiento, no bug

**Síntoma**: code-reviewer ejecuta, lee el filesystem, detecta que la precondición no se cumple, y se auto-bloquea con un comentario largo explicando qué falta.

**NO es bug**. Es el agente siendo honesto: prefiere esperar a inventar un veredicto.

**Reconocer el patrón**: en `task_events` o `task_comments`, buscar:
- `kind = 'blocked'`
- `author = 'code-reviewer'`
- body contiene: "Precondición", "FAIL", "necesita", "no existe"

**Acción correcta**:
1. Leer el comentario del code-reviewer
2. Resolver la precondición (Nivel 0/1 housekeeping: sync, crear, patch literal)
3. `hermes kanban unblock <id>` para que re-evalúe
4. NO saltar el re-QA — es la única manera de garantizar barra 10/10

**Anti-patrón**: si recibes un blocked y haces "archive + nueva card", pierdes el contexto del QA y reintroduces el mismo bug.

## Pitfall 5: `hermes kanban create --title` y `--initial-status ready` no existen

**Síntoma 1**: `hermes kanban create --title "X" ...` retorna `unrecognized arguments: --title`.

**Causa**: el `title` es **posicional**, no flag. Y `--initial-status` solo acepta `blocked` o `running` (no `ready`).

**Receta correcta**:
```bash
# Mal:                              # Bien:
hermes kanban create \              hermes kanban create \
  --title "X" \                       --assignee code-builder \
  --initial-status ready \            --initial-status running \
  ...                                 --tenant foo \
                                     --body "..." \
                                     "X"   # ← title va al final, posicional
```

**Síntoma 2**: querés que la card arranque en `ready` para que el dispatcher la tome cuando pueda. `--initial-status` no acepta `ready`.

**Workaround verificado** (skills-migration Fase 4):
```bash
# 1. Crear en running
hermes kanban create --initial-status running "Card X" ...

# 2. Si los parents aún no terminaron, el dispatcher NO la promueve a ready
#    porque respeta el DAG. Esperar a que los parents estén done y luego
#    dispatch manual:
hermes kanban dispatch --max N
```

**Implicación**: si necesitás arrancar en `ready`, **no existe flag** — depende de que el DAG se lo permita al dispatcher. Para forzar promoción: `hermes kanban promote --force <id>` (post-eliminar links problemáticos).

## Pitfall 6: `task_links` usa `parent_id`/`child_id`, no `parent_task_id`/`child_task_id`

**Síntoma**: query SQL manual con `parent_task_id` retorna `no such column`. Insertar fila a mano con la convención vieja falla silenciosamente.

**Esquema real** (verificado en `~/.hermes/kanban.db`):
```sql
CREATE TABLE task_links (
    parent_id  TEXT NOT NULL,
    child_id   TEXT NOT NULL,
    PRIMARY KEY (parent_id, child_id)
);
```

**Sentido del link**: `parent_id` es la card que **debe completarse primero**; `child_id` es la que **espera**. El child no se despacha hasta que el parent esté `done`. Si lo invertís, el dispatcher nunca spawnnea el child.

**Trampa operativa**: el wrapper `kanban-create-safe` y `kanban_decompose` linkean con el orden correcto. Pero si vos creás cards a mano con `hermes kanban link`, asegurate de pasar PRIMERO el padre, SEGUNDO el hijo:
```bash
hermes kanban link <padre_id> <hijo_id>   # ✅ correcto
hermes kanban link <hijo_id> <padre_id>   # ❌ invertido: spawn bloqueado
```

**Verificación post-link**:
```bash
sqlite3 ~/.hermes/kanban.db "SELECT * FROM task_links WHERE parent_id='<p>';"
```

## Pitfall 7: `enjambre-auto-repair` reasigna cards a `glm-dev` aunque hagas `reassign` manual

**Síntoma**: reasignás 8 cards a `code-builder` con `hermes kanban reassign --reclaim`, ves `status=ready, assignee=code-builder` en la DB, pero a los 5 min el auto-repair detecta "8 ready pero 0 corriendo" y re-spawnnea con `glm-dev`.

**Causa raíz** (verificado en `~/.hermes/state/enjambre-auto-repair.log`):
```
[06:35:47] 🚀 8 cards ready pero 0 corriendo. Forzando dispatch...
Spawned: 3
  - t_10f44134  ->  glm-dev
```

El script tiene en línea 164: `hermes kanban dispatch --max 3`. El dispatcher decide profile por routing interno y elige `glm-dev` por algún criterio (carga, modelo, etc.). **NO respeta el assignee previo cuando re-spawnnea desde `ready`.**

**Workaround obligatorio** (verificado en 2026-06-23):
```bash
# 1. Pausar el auto-repair temporalmente
hermes cron pause 31caf724b193   # ID del cron auto-repair

# 2. Reasignar todas las cards deseadas
for id in t_X t_Y t_Z; do
  hermes kanban reassign "$id" code-builder --reclaim --reason "glm-dev sin saldo"
done

# 3. Dispatch manual (respeta el assignee si está recién actualizado)
hermes kanban dispatch --max 8

# 4. Verificar que los workers spawneados son del profile correcto
ps aux | grep "hermes.*-p code-builder" | grep -v grep | wc -l   # esperado: 8

# 5. Reanudar el auto-repair
hermes cron resume 31caf724b193
```

**Solución permanente pendiente** (issue): `enjambre-auto-repair.sh` debería respetar el assignee manual, o al menos excluir profiles sin saldo antes de forzar dispatch. No tocar todavía — requiere coordinación con el dispatcher de Hermes upstream.

## Pitfall 8: `terminal(command)` con `&` o `nohup` es RECHAZADO por el wrapper

**Síntoma**: intentás lanzar un watcher en background con `nohup /tmp/watcher.sh > /dev/null 2>&1 &` y el terminal retorna error "Foreground command uses shell-level background wrappers".

**Causa**: el wrapper de shell detecta patrones de escape (`nohup`, `disown`, `setsid`, trailing `&`) y los rechaza para mantener control sobre el ciclo de vida de los procesos.

**Receta correcta** (verificado 2026-06-23):
```python
# Mal: terminal(command="nohup script.sh &", background=True)
# Bien: dejar que el wrapper maneje el backgrounding
terminal(
    command="/tmp/watcher.sh",  # sin & ni nohup
    background=True,
    notify_on_complete=True,    # ← clave para saber cuándo termina
    timeout=1800
)
```

**Implicación para scripts temporales**:
- Si vas a crear un watcher (`wait_fase4_v2.sh` etc.), **NO lo ejecutes con `nohup &`**
- Usa `terminal(background=True, notify_on_complete=True)`
- El session_id retornado te permite `process(action='poll')` después
- Cuando recibas la notificación de `notify_on_complete`, el watcher ya terminó

## Resumen de recetas

| Pitfall | Receta | Comando clave |
|---|---|---|
| `--parent` se ignora | 4 pasos: create padre → create hijo → link → unblock si blocked | `hermes kanban link <p> <c>` |
| `--assignee` reasignado | Verifica con `kanban show`, no forces | `hermes kanban show <id>` |
| QA espera N hijos | `--initial-status blocked` + polling + unblock manual | `hermes kanban unblock <id>` |
| code-reviewer self-block | Lee el comentario, resuelve precondición, unblock | N/A (es señal, no acción) |
| `--title` y `--initial-status ready` | `title` es posicional, `--initial-status` solo acepta blocked/running | `hermes kanban create "X" --initial-status running ...` |
| `task_links` invertido | columnas son `parent_id`/`child_id`, link va PRIMERO padre | `hermes kanban link <padre> <hijo>` |
| auto-repair reasigna a glm-dev | pausar cron + reassign + dispatch + reanudar | `hermes cron pause 31caf724b193` |
| `nohup &` rechazado por wrapper | usar `terminal(background=True, notify_on_complete=True)` | ver receta arriba |
