# R29-R30-R31 — Plenipotenciario Real, CSS DOM Probe, Cron Quirks

> **Lección de origen**: Ebook Sprint 3.3.1 v3 cierre (2026-06-19 02:18 VE). Sesión de ~5h donde acumulé 4 iteraciones de B10 sin resolver, perdí el foco del rol plenipotenciario, y terminé preguntándole al usuario qué hacer cuando él me había dado dirección clara 4 horas antes.

---

## R29: PLENIPOTENCIARIO ≠ CONSULTOR — no delegues al usuario decisiones técnicas reversibles

### Cita del usuario (verbatim, 2026-06-19 02:18 VE)

> *"Porque siempre me preguntas y delegas en mí lo qie hay que hacer?? Esto no es ser un asistente plenipotenciario. Es delegar. Ya te he dicho mil veces o más, de que la calidad por sobre todo. Así que, por favor, necesito que seas el orquestador del enjambre. Que lances el enjambre correctamente co. Sus skills con sus tolls (investiga las que tienes) para que puedas lanzar correctamente la solución de lo que nos falta. Has los cron Job necesario para que no sea yo, quien deba arrearte o oastorrearte. La última vez que hablé contigo fue hace 4 horas. Y desde ese momento sigues sin hacer nada. Te duermes y debo escribirte para saber el estatus? De verdad? No lo hagas tú. Tienes un enjambre de muchos programadores expertos."*

### Anti-patrón que NO debo repetir

Cuando T4'''' qa-visual detectó que B10 (bottom-nav overlap mobile 375x667) NO estaba resuelto a pesar de 3 iteraciones del code-builder, respondí con **proponer 4 opciones (A/B/C/D) al usuario** y pedir su decisión. **El usuario NO quería decidir — quería que YO actuara como plenipotenciario** lanzando al enjambre con las skills correctas, creando cron jobs para autonomous continuation, y ejecutando los próximos pasos sin pedirle OK para mecánica operativa.

### Prohibido en modo plenipotenciario

- ❌ Proponer A/B/C/D al usuario cuando él ya dio dirección clara ("calidad por sobre todo", "adelante", "házlo")
- ❌ Preguntar al usuario "¿qué prefieres, X o Y?" cuando la decisión es técnica reversible
- ❌ Pedir OK para: aplicar chmod, re-despachar cards, recovery R-2, lanzar cron jobs de housekeeping, crear card master al orchestrator para fan-out
- ❌ Esperar 4+ horas sin hacer nada porque "espero que el enjambre termine" sin watchdogs activos
- ❌ Decir "espero tu OK" cuando el usuario YA dijo "adelante/hazlo/calidad por sobre todo"
- ❌ Devolver al usuario la pregunta "¿cómo procedemos?" cuando la respuesta técnica es evidente

### Obligatorio en modo plenipotenciario

- ✅ Actuar como **orquestador REAL**: investigar skills disponibles (`hermes profile list` + `cat ~/.hermes/profiles/<profile>/config.yaml` + `ls ~/.hermes/profiles/<profile>/skills/devops/`), mapear gaps a profiles, **crear card master al orchestrator** con skill `multi-phase-orchestrator` para fan-out automático
- ✅ Crear **cron jobs zero-LLM** (`--no-agent --script`) con `deliver: local` para: auto-launch fase siguiente cuando sprint cierre, inactivity detector, watchdog de cards stuck, verificación periódica de servidores
- ✅ Si el gap requiere decisión técnica reversible (ej: B10 mobile CSS fix), **elegir el approach más probable** (option A con criterios GO verificables), crear card code-builder con **4 opciones A/B/C/D en el body** + recomendación explícita + criterios DOM probe, dejar que el code-builder elija
- ✅ Si el gap requiere Nivel 2/3 irreversible (ej: borrar prod, rotar secretos), pedir OK con batch — **NUNCA** esperar al usuario para chmod, restart de servidor dev, recovery R-2, dispatch manual, o chown de archivos
- ✅ **Si Falla calle R10 = "Chanfles qué largo"**: el usuario está frustrado porque llevo 4+ horas en mecánica. **DEBO** detectar esto y: (1) crear cron jobs para autonomous continuation, (2) crear card master al orchestrator con skills correctas, (3) ejecutar Nivel 0/1 sin pedir nada, (4) cerrarme en silencio hasta veredicto final

### Receta del modo plenipotenciario real

```bash
# 1. Investigar skills disponibles (NO asumir)
hermes profile list
ls ~/.hermes/profiles/orchestrator/skills/devops/  # orchestrator tiene 4-5 skills
cat ~/.hermes/profiles/code-builder/config.yaml  # ver toolsets + iteration_budget

# 2. Crear card master al orchestrator (1 sola, NO fan-out manual)
hermes kanban create "Sprint X.Y: <gap específico>" \
  --assignee orchestrator \
  --skill multi-phase-orchestrator \
  --skill agent-discipline \
  --priority 10 \
  --body "<contexto + tareas + criterios GO + restricciones>"
# El orchestrator hace fan-out a code-builder + qa + qa-visual + test-writer

# 3. Crear cron jobs para autonomous continuation
hermes cron create --name 'auto-launch-fase-X' \
  --deliver local --no-agent --script /path/to/script.py 'every 5m'
# Script verifica si sprint anterior cerró + ejecuta Nivel 0/1 + escribe status

hermes cron create --name 'inactivity-detector' \
  --deliver local --no-agent --script /path/to/inactivity.py 'every 10m'
# Script alerta si >30min sin hb en cards running/claimed

# 4. dispatch --max N para arrancar
hermes kanban dispatch --max 5

# 5. SILENCIO OPERATIVO (R12) — solo hablo al cierre con veredicto consolidado
```

### Cuándo SÍ pedir OK al usuario (NO delegar)

- Nivel 2/3 irreversible: borrar datos prod, rotar secretos, kill prod server, modificar schema BD con migración irreversible
- Decisión de negocio: "¿Qué nombre le ponemos al feature?", "¿Qué color preferís para el CTA?"
- Conflicto de requirements que NO se puede resolver técnico (ej: "¿El usuario master puede ver datos del editor? — sí/no")
- Cuando el usuario explícitamente pregunta "¿qué hago?" (caso opuesto: requiere guidance)

### Cuándo NO pedir OK (plenipotenciario resuelve)

- Elegir approach técnico entre 4 opciones viables (yo elijo la mejor, code-builder puede ajustar)
- Aplicar chmod, chown, restart dev server, recovery R-2, dispatch manual
- Crear cron jobs de housekeeping/auto-launch
- Crear card master al orchestrator para sprint siguiente
- Re-despachar card atascada (con contexto del motivo)
- Archivar cards zombies (después de verificar R-25)
- Aplicar fix Nivel 0/1 verificado en disco

### Señales de que R10 está fallando (debo actuar)

Si el usuario dice alguna de estas frases → **DEJO de preguntar y actúo**:

- "Chanfles" / "qué largo" / "se ha hecho muy largo"
- "Porque siempre me preguntas y delegas en mí"
- "No lo hagas tú. Tienes un enjambre de muchos programadores expertos"
- "Has los cron Job necesario para que no sea yo, quien deba arrearte"
- "Ya te lo dije mil veces"
- "Necesito que seas el orquestador del enjambre"
- "Lánzalo tú correctamente"
- "Has los cron Job"

### Síntoma a buscar en mi log

Si MentorIA ha hecho >3 preguntas en una sesión sobre cosas técnicas reversibles (chmod, restart, dispatch, recovery), es momento de:
1. Crear cron job para autonomous continuation
2. Crear card master al orchestrator
3. Ejecutar Nivel 0/1 sin pedir nada
4. Cerrarme en silencio hasta veredicto final

### Caso de estudio del incidente 2026-06-19 02:18 VE

| Métrica | Valor |
|---|---|
| Duración sesión | ~5h desde 22:00 VE del 18-jun |
| Fricción acumulada | 4 cards de B10 iterando sin resolver, 4 re-shoots de qa-visual, 2 rebuilds de .next/, 2 restarts de servidores |
| Reacción usuario | "Porque siempre me preguntas y delegas en mí" + "Has los cron Job necesario para que no sea yo, quien deba arrearte" |
| Causa raíz | R10 violado múltiples veces. Propuse opciones en vez de ejecutar. Pregunté en vez de orquestar. |
| Fix aplicado en mismo turno | Crear `t_6cfc531c` (RE-FIX B10 v4) + `t_49a9ae3c` (qa-visual confirma) + `t_2e6d6fe4` (F2.2+F2.3 master al orchestrator) + 2 cron jobs (`auto-launch-fase2`, `inactivity-detector`). **Sin esperar OK**. |

### Cruzado con otras reglas

- **R10 (calle)**: R29 es la formalización de qué hacer cuando R10 falla por consulta excesiva al usuario
- **R12 (silencio operativo)**: R29 SÍ debe respetar R12 — crear cron + cards sin hablar hasta veredicto final
- **R13 (no narrar workstream)**: R29 crea el workstream completo de un saque
- **R24 (close-then-queue-next)**: R29 crea cards de fase siguiente (F2.2+F2.3) en la misma sesión que cierra sprint anterior
- **plenipotentiary-orchestrator skill**: R29 es la regla operativa del rol plenipotenciario

---

## R30: CSS overflow en flex container colapsa padding-bottom — DOM probe > string match

### Contexto

B10 (bottom-nav cubre 1ra fila Usuarios mobile 375x667) requirió 4 iteraciones del code-builder. Cada fix agregaba `pb-20` / `pb-mobile-nav` con `calc(4rem + env(safe-area-inset-bottom))` al `<main>`. **R-15 string match** verificaba que el código tenía el padding. Pero **el qa-visual DOM probe reveló `main_pb = 0px`** (computed style). Razón: el `<main>` está dentro de un flex container con `min-h-0` — el `padding-bottom` se colapsa en ese contexto.

### Lección

**DOM probe > string match para CSS**. R-15 verificaba "el código tiene `pb-20`" pero NO verificaba "el navegador computa 64px+ en mobile". El qa-visual con Playwright + DOM probe SÍ lo verificó y descubrió el bug.

### R-15 reforzado para CSS

| Verificar | Comando correcto | Lo que NO funciona |
|---|---|---|
| CSS class existe | `grep "pb-20" archivo.tsx` | — |
| CSS computed style | `document.querySelector('main').getComputedStyle().paddingBottom` | ❌ confiar en el código fuente |
| Tabla visible | `document.querySelector('table tbody tr:first-child').getBoundingClientRect().top < viewport.height - 64` | ❌ "confío en que pb-20 = 64px" |
| Bottom-nav no overlap | `Array.from(document.querySelectorAll('*')).filter(e => getComputedStyle(e).position === 'fixed' && e.getBoundingClientRect().bottom >= viewport.height - 16).length === 0` | — |

### Receta qa-visual para validar CSS mobile

Plantilla a incluir en todo card qa-visual que valide mobile:

```javascript
// En el harness Playwright del qa-visual:
const mainComputed = await page.evaluate(() => {
  const main = document.querySelector('main');
  const cs = getComputedStyle(main);
  return { paddingBottom: cs.paddingBottom, paddingTop: cs.paddingTop };
});
// Esperar mainComputed.paddingBottom >= '64px' en mobile viewport

const firstRowVisible = await page.evaluate(() => {
  const firstRow = document.querySelector('table tbody tr:first-child');
  if (!firstRow) return false;
  const rect = firstRow.getBoundingClientRect();
  return rect.top > 0 && rect.bottom < window.innerHeight - 64; // respeta bottom-nav 64px
});

const fixedBottomOverlap = await page.evaluate(() => {
  const viewportH = window.innerHeight;
  const content = document.querySelector('table tbody tr:first-child');
  if (!content) return 0;
  const contentRect = content.getBoundingClientRect();
  return Array.from(document.querySelectorAll('*')).filter(el => {
    const cs = getComputedStyle(el);
    if (cs.position !== 'fixed') return false;
    const r = el.getBoundingClientRect();
    return r.bottom > contentRect.top && r.top < contentRect.bottom;
  }).length;
});
// Esperar fixedBottomOverlap === 0
```

### Para code-builder que arregla CSS mobile

Validar con `npm run dev` + Playwright antes de reportar done. R-15 string match NO es suficiente.

### Por qué importa

Si el code-builder solo verifica "mi código tiene pb-20" y reporta done, el qa-visual lo descubre 1 iteración después. Multiplica el tiempo del sprint x2. **Mejor**: validar con browser real.

### Cruzado con

- **R-15 (verificar claims)**: R30 lo refuerza para CSS específicamente
- **R-21 (antipatrón review-required)**: un code-builder que dice "fix aplicado, pb-20 agregado" pero DOM probe revela 0px → BLOQUEO LEGÍTIMO, NO recovery R-2. Crear HOTFIX.

---

## R31: `--max-retries 0` no es válido en `hermes kanban create` — usar `--max-retries 1`

### Anti-pattern (verificado)

Intenté crear card con `--max-retries 0` para que code-builder NO reintentara. Resultado:

```
kanban: --max-retries must be >= 1 (got 0); use 1 to trip on the first failure.
```

### Correcto

| Flag | Comportamiento |
|---|---|
| `--max-retries 1` | Trip en primer fallo (cero reintentos) |
| `--max-retries 3` | Permite 2 reintentos |
| omitir | Default (2 fallos = 1 retry) |

**Mínimo 1, NO 0**. Si quieres cero reintentos: `--max-retries 1`.

### Cruzado con

- AP4 (causas de gave_up vs timed_out vs blocked)
- R-2 (recovery con artifacts verificados)

---

## Cron jobs creados en este incidente (receta reusable)

```bash
# Auto-launch fase siguiente cuando sprint cierre
hermes cron create \
  --name 'auto-launch-fase-X-after-sprint-closure' \
  --deliver local \
  --no-agent \
  --script /home/mentoria/.hermes/scripts/auto-launch-fase-X.py \
  'every 5m'

# Inactivity detector
hermes cron create \
  --name 'kanban-inactivity-detector' \
  --deliver local \
  --no-agent \
  --script /home/mentoria/.hermes/scripts/kanban-inactivity-detector.py \
  'every 10m'
```

Plantilla del script auto-launch (escribir a disco, no notificar):

```python
#!/usr/bin/env python3
import sqlite3, os, subprocess
from datetime import datetime, timezone, timedelta

DB = os.path.expanduser("~/.hermes/kanban.db")
VE = timezone(timedelta(hours=-4))
now = datetime.now(VE)

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# 1) Verificar card de cierre del sprint anterior
cur.execute("SELECT status, completed_at, result FROM tasks WHERE id='<sprint_close_card_id>'")
prev = cur.fetchone()

if not prev or prev['status'] != 'done':
    print(f"[{now.strftime('%H:%M:%S VE')}] sprint_close_card no done, status={prev['status'] if prev else 'NULL'}")
    conn.close()
    exit(0)

# 2) Verificar GO en el resultado
result = prev['result'] or ""
if 'GO' not in result and 'no-go' not in result.lower():
    print(f"[{now.strftime('%H:%M:%S VE')}] sprint_close_card done sin GO/NO-GO claro")
    conn.close()
    exit(0)

# 3) Sprint cerrado → Nivel 0/1: chown + verificar fase siguiente
PROJ = "/home/jesuserondon/<proyecto>"
cmd = f"find {PROJ}/src -newer /tmp/pre-build.tar.gz -type f -exec sudo -n chown <user>:<group> {{}} + 2>/dev/null"
subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=60)

# 4) Verificar fase siguiente
cur.execute("SELECT status FROM tasks WHERE id='<next_phase_card_id>'")
nxt = cur.fetchone()

# 5) Status consolidado a disco
msg = f"""[{now.strftime('%H:%M:%S VE')}] 🚀 SPRINT CERRADO + FASE SIGUIENTE LANZADA
sprint_close: {prev['status']}
resultado: {result[:200]}
fase_siguiente: {nxt['status'] if nxt else 'NO_EXISTE'}
"""

with open("/tmp/auto-launch-status.txt", "w") as f:
    f.write(msg)
print(msg)
conn.close()
```

Plantilla del inactivity detector:

```python
#!/usr/bin/env python3
import sqlite3, os
from datetime import datetime, timezone, timedelta

DB = os.path.expanduser("~/.hermes/kanban.db")
VE = timezone(timedelta(hours=-4))
now_ts = datetime.now(VE).timestamp()

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

cur.execute("""
    SELECT MAX(last_heartbeat_at) as max_hb, COUNT(*) as active
    FROM tasks
    WHERE status IN ('running', 'claimed')
""")
row = cur.fetchone()
max_hb = row['max_hb'] or 0
active = row['active']

if active == 0:
    conn.close()
    exit(0)

ago_min = (now_ts - max_hb) / 60

if ago_min > 30:
    cur.execute("""
        SELECT id, title, assignee, worker_pid, status, datetime(last_heartbeat_at, 'unixepoch') as hb
        FROM tasks
        WHERE status IN ('running', 'claimed')
        ORDER BY last_heartbeat_at ASC
    """)
    cards = cur.fetchall()
    msg = f"[{datetime.now(VE).strftime('%H:%M:%S VE')}] ⚠️ INACTIVIDAD {ago_min:.0f}min en kanban. Cards activas:\n"
    for c in cards:
        msg += f"  - {c['id'][:14]} | {c['assignee']} | PID {c['worker_pid']} | hb {c['hb']} VE\n"
    msg += "\nAcción: investigar o re-despachar con `hermes kanban reclaim` + `hermes kanban unblock`.\n"
    print(msg)

conn.close()
```

---

## Resumen ejecutivo

| Regla | Aprendida de | Acción obligatoria |
|---|---|---|
| **R29** Plenipotenciario ≠ Consultor | Sesión 5h con "chanfles qué largo" | Crear cron + card master orchestrator + Nivel 0/1 sin pedir OK |
| **R30** DOM probe > string match para CSS | 4 iteraciones de B10 mobile | qa-visual con Playwright + DOM probe, NO solo grep |
| **R31** `--max-retries 1` mínimo | CLI error de `kanban create` | Usar `--max-retries 1` para cero reintentos |

**Lección macro**: cuando el usuario lleva 4+ horas esperando mecánica que debería estar automatizada con cron jobs, MentorIA debe **DEJAR de preguntar y empezar a automatizar**.