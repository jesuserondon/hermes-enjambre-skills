---
name: multi-phase-orchestrator
description: "Decompose a large project into N phases via the `strategist` profile, execute ONE phase at a time, and wait for the user's OK between phases. CARGAR SIEMPRE que el usuario diga: enjambre, workers, multi-fase, planifica, divide el proyecto, fase N, ejecutar todas las fases. Use when the user says \"build a SaaS\", \"build a complete e-commerce\", \"build Quiniela Fase 1+2+3+...\", \"this is a big project\", \"break it down\", or pastes a prompt >500 words describing multiple deliverables. Do NOT use for small apps (use `devops:kanban-orchestrator` + the `_SPEC.md` pattern instead) or for one-shot reasoning tasks (use `delegate_task`)."
version: 0.5.0
platforms: [linux, macos]
author: MentorIA (M3) + Jesús Rondón
created: 2026-06-11
updated: 2026-07-09
metadata:
  hermes:
    tags: [orchestration, multi-phase, planning, strategist, kanban, multi-agent, handoff, follow-up]
    related_skills: [devops:kanban-orchestrator, devops:hermes-orchestrator-system, devops:kanban-worker, devops:meta-orquestador-v2]
---

# Multi-Phase Orchestrator — The Rocket Pattern 🚀

> **Analogy:** A NASA rocket is built and launched in stages. If Stage 1 fails, the whole vehicle is recoverable. If you couple everything into one monolithic launch and Stage 1 explodes, you lose everything. This skill is the **stage-coupler**: it decomposes a large project into independent stages (phases), executes one at a time, and waits for human approval between each launch.

> **Relationship to other skills:**
> - `devops:kanban-orchestrator` is the engine for ONE phase (the fan-out + `_SPEC.md` pattern with T1, T2.5, T3, T4).
> - `devops:hermes-orchestrator-system` is for SETTING UP the multi-agent system (creating profiles, MCPs, cron).
> - **`multi-phase-orchestrator` is the meta-engine**: it tells the Kanban "this project has N phases; spawn phase 1 now, wait for OK, spawn phase 2, etc."
> - **`devops:meta-orquestador-v2`** is the CANONICAL procedure source for operating the enjambre post-2026-06-23. This skill handles multi-phase decomposition; for the full enjambre operating manual (handlers, SOUL rules P-16/P-17/P-18, script-backed pattern), load `meta-orquestador-v2` first.

## When to use this skill (trigger conditions)

Load this skill if ANY of the following are true:

1. The user prompt is >500 words and describes multiple distinct deliverables (e.g., "build me a platform with auth, dashboard, payment, email, analytics").
2. The user explicitly says "this is a big project", "break it down", "do it in phases", "by stages", "step by step".
3. The user mentions a previous phase: "Quiniela Fase 2", "next phase", "continuation of...".
4. You (M3 orchestrator) detect that fanning out 3+ tasks directly would exceed 50 turns of worker budget without a checkpoint.
5. The user wants a quality gate (human review) between major work blocks.

**Do NOT use** if the request is a single small app, a one-shot task, a quick lookup, or a recurring cron job. For those, use `devops:kanban-orchestrator` (fan-out) or `delegate_task` (one-shot) or `cronjob` (recurring).

## The 7-step rocket flow

### Step 0 — Inventory + classify the project size

Before anything, run the inventory commands to ground yourself in the real system state:

```bash
hermes profile list                    # discover available specialists
hermes kanban list --limit 5           # see if a project is already in flight
ls ~/workspace/                        # check existing project roots
ss -tlnp 2>/dev/null | grep -E ':3005|:6379|:9090|:7680|:80|:443'   # check used ports
```

**Ports snapshot (added 2026-06-17, user request hard rule):** The user said *"Cuando valla a usar puertos? Asegurare que no estén ocupados. Documéntalos."* — applies to any multi-phase project that introduces new services (Docker containers, daemons, long-running workers, debug dashboards). **The orchestrator MUST document ports BEFORE creating the first code-builder card for any phase that introduces new services.** Create `Puertos-Fase-<N>.md` at the workspace root with: ports currently in use (verified via `ss -tlnp | grep`), ports reserved for upcoming phases (with the service that will use each), and a "zero new ports" declaration if the phase reuses existing ports. Include the path to the ports doc in every code-builder card body — e.g. *"PUERTOS: <path>. Cero puertos nuevos, solo :3005 y :6379"*. Verified pattern: 2026-06-17 Ebook Fase 2.1, `/home/mentoria/workspace/Proyecto Ebook/Puertos-Fase-2.md`.

**Dual-user topology check (added 2026-06-17, Ebook Fase 2.1, hard rule):** If the project's source code lives under a DIFFERENT user's home (e.g. `/home/jesuserondon/<proyecto>/` owned by `jesuserondon:ops-team`) and the enjambre workers run as `mentoria`, the orchestrator MUST apply the dual-user worker pattern from `kanban-orchestrator` (see pitfall "Dual-user worker pattern"). Concretely: (1) every code-builder/test-writer card body MUST include the project path so the worker knows where to ship artifacts, (2) every code-reviewer card body MUST say *"Audit `/home/<other-user>/<proyecto>/`, NOT the snapshot at `/produccion/`"*, (3) the orchestrator should plan `/tmp/finish_t<N>.sh` recovery scripts ahead of time. The 2026-06-17 Ebook session had 3 cards hit this boundary in a single phase — pre-planning would have saved 30+ minutes of recovery work.

Then classify the project into one of three sizes — this determines how many phases you'll propose:

| Size | Indicators | Suggested phase count | Example |
|---|---|---|---|
| **Liviano** | 1 deliverable, <300 LOC, 1 worker, 1-2 days | 1 phase (skip multi-phase; use `kanban-orchestrator` directly) | "Add a logout button to the website" |
| **Medio** | 2-4 deliverables, multiple workers, multiple files | 2-3 phases | "Quiniela Mundial 2026 Fase 1 (auth only)" |
| **Heavy** | 5+ deliverables, 3+ domains, security + performance + UX | 3-6 phases, possibly with sub-phases | "Full SaaS with auth, billing, dashboard, API, email, analytics" |

**Decision rule:** if size = liviano, EXIT this skill and use `devops:kanban-orchestrator` with the standard 4-5 task fan-out. Only proceed here for medio or heavy.

### Step 1 — Spawn the strategist to design the phases

Create a Kanban task assigned to the `strategist` profile. The strategist's job is to produce a `plan_fases.md` that YOU will later translate into Kanban tasks.

```python
plan_task = kanban_create(
    title="Multi-phase plan: <project name>",
    assignee="strategist",   # DeepSeek V3.2 — reasoning model
    body="""
Eres el ESTRATEGA del enjambre. Tu trabajo es diseñar el plan de fases de un proyecto grande.

PROYECTO: <paste user's original prompt here verbatim>

CONTEXTO DEL SISTEMA:
- Perfiles disponibles: <paste `hermes profile list` output>
- Workspace: <absolute path where the project will live, e.g. /home/mentoria/workspace/<project>>
- Drive folder: <existing or new — get the ID via Google API>

ENTREGABLE: escribe un archivo `plan_fases.md` en el workspace del proyecto con esta estructura EXACTA:

# Plan de Fases: <project name>

## Resumen ejecutivo
- Tamaño detectado: liviano | medio | heavy
- Número de fases: N
- Tiempo estimado total: Xh
- Perfil principal: <name>

## Fase 1: <nombre>  ← la más crítica, sin esto no hay nada
- **Objetivo**: ...
- **Entregable**: archivos/concreto verificable
- **Criterios de salida (verificables)**:
  - [ ] ...
  - [ ] ...
- **Sub-tasks internas** (grafo):
  - T1.1 code-builder: ...
  - T1.2 code-builder: ...
  - T1.3 code-reviewer: parents=[T1.1, T1.2]
  - T1.4 test-writer: parents=[T1.3]
  - T1.5 qa+Drive: parents=[T1.4]
- **Variables/outputs que Fase 2 va a necesitar**:
  - <ej: schema de la DB, paleta de colores, contratos de API, credenciales>
- **Riesgos de seguridad/performance a considerar**:
  - <ej: rate limiting en register, hashing de passwords, CORS>
- **Tiempo estimado**: Xh

## Fase 2: <nombre>
- **Objetivo**: ...
- **Depende de Fase 1**: Sí, específicamente de <qué outputs>
- ... (mismo formato)

## Fase N: ...
... (todas las fases)

## Consideraciones globales
- **Seguridad**: <resumen de qué se debe cuidar across phases>
- **Performance**: <límites, métricas, decisiones de arquitectura>
- **Mejores prácticas de programación**: <clean code, testing, docs, etc.>
- **Stack consistente**: <lenguajes, frameworks, librerías que NO deben cambiar entre fases>
- **Cómo abortar/reiniciar**: <qué hacer si una fase falla, qué artefactos quedan en disco>

## Mapa de archivos compartidos entre fases
| Archivo | Fase 1 escribe | Fase 2 lee | Fase 3 modifica | Merge strategy |
|---------|---------------|------------|----------------|----------------|
| ... | ... | ... | ... | ... |

## Topología de instalaciones (si aplica)
- mentoria: qué instala, dónde, con qué permisos
- jesuserondon (u otros): qué necesita, qué binarios
- Grupo ops-team: archivos compartidos, chown + chmod
- Docker: qué servicios, dónde, con qué PUID/PGID
- Volúmenes: paths, owners, modos

## Riesgos del plan
- <qué puede salir mal, ej: "Fase 3 depende de un API externa que puede cambiar">
- <trade-offs entre opciones>

NO escribas código. NO ejecutes nada. SOLO el plan_fases.md. Cuando termines, sube el archivo a Google Drive carpeta del proyecto y responde con: "Plan listo en <ruta>".
    """,
    tenant=os.environ.get("HERMES_TENANT"),
)["task_id"]
```

**Why this works:** the strategist is a reasoning model (DeepSeek V4-Pro). It excels at decomposing complex problems. The Kanban handles the async lifecycle. You get back a structured `plan_fases.md` in 2-5 minutes.

**Topología section is required when** the project spans multiple users (mentoria vs jesuserondon), requires Docker services (PUID/PGID), or installs system packages (apt). Verified pattern from 2026-06-17 Ebook: the strategist filled in the section completely (Pandoc via apt, Docker asciidoctor with PUID=1000, ops-team group with setgid 2775, dual-user install scripts).

**Step 1 variant: request alternative strategies (Plan A vs Plan B)**

If the user says "dame opciones", "no sé qué enfoque usar", or the project is heavy (5+ fases), ask the strategist for **2 alternative plans** instead of 1. Modify the `body` of the strategist task to include:

```
ALTERNATIVAS: sí, 2 propuestas

Propuesta A (conservadora): <stack conocido, menos riesgo, más rápido>
Propuesta B (ambiciosa): <stack nuevo, más escalable, más riesgo>

Cada una con su propio plan_fases.md (plan_fases_A.md, plan_fases_B.md).
Incluye una sección "Trade-offs A vs B" al final comparando:
- Tiempo estimado total
- Riesgo técnico (bajo/medio/alto)
- Deuda técnica esperada
- Escalabilidad futura
```

In Step 2, present both plans side-by-side and let the user pick. Only after the user chooses, proceed to Step 3 with the selected plan.

### Step 2 — Review the plan with the user (HUMAN-IN-THE-LOOP)

When the strategist reports back, **DO NOT auto-execute**. Perform the following checks first:

1. **Profile Alignment Check:** Run `hermes profile list` and verify that every profile assigned in `plan_fases.md` (e.g., `code-builder`, `test-writer`) actually exists in the system. If any profile is missing, notify the user immediately: *"El perfil X propuesto por el estratega no está configurado en este servidor. ¿Creamos el perfil o usamos Y en su lugar?"*.
2. **Sprint vs Fase terminology check:** if the user uses "Sprint N" and the plan uses "Fase N", confirm whether they're equivalent or whether Sprint is a sub-sprint inside Fase. Mirror the user's vocabulary in all responses.
3. Show the user the `plan_fases.md` content (or a summary if it's long).
4. Present your assessment: "Do these phases make sense? Anything missing? Want to merge Fase 2 and 3?"
5. Wait for explicit OK ("dale", "aprobado", "procede", "anda") or feedback ("quita la fase 3", "combina 2 y 3", "agrega X").

If the user gives feedback, **loop back to Step 1** with the strategist, passing the user's feedback as a comment on the strategist's task. Iterate until the user approves.

**Anti-pattern:** never auto-execute the plan without showing it to the user. The whole point of multi-phase is human control at the seams.

**Atomic mode confirmation (added 2026-06-17, user-explicit pattern):** if the user's prompt contains *"espero los resultados"*, *"no me preguntes"*, *"no me pastorees"*, *"arranca todo"*, *"sigue tú"*, *"yo no quiero estar gestionando"* — confirm atomic mode ONCE in this step (e.g. *"OK, modo atómico activado. Ejecuto Fase 1 → 2 → 3 sin pedirte OK entre fases. Te aviso solo al final de cada fase con GO/NO-GO"*) and proceed. See §4.2 below for the atomic-mode rules.

**Dependency validation (before translating to Kanban tasks):**

Before Step 3, run this mental check on the plan:

1. Draw the phase graph: Fase 1 → Fase 2 → Fase 3 → ... → Fase N.
2. For each phase, verify that its dependencies only point BACKWARD (to lower-numbered phases).
3. If any phase depends on a HIGHER-numbered phase, it's a circular dependency → send the plan back to the strategist with a comment: `"Fase X depende de Fase Y pero Y > X. Corrige."`
4. Verify that Fase 1 has NO dependencies (it's the root) and Fase N is the integration/synthesis phase.
5. If the dependency graph is not a DAG (directed acyclic graph), the dispatcher will deadlock — both phases wait for each other and neither ever runs.

### Step 3 — Translate plan_fases.md into Kanban tasks (one per phase)

For each phase in the approved plan, create ONE Kanban task. **Only Fase 1 starts in `ready`; Fases 2..N start in `scheduled` (or `todo` with explicit parent link to the previous phase).**

In **atomic mode**, pre-create ALL phases with `parents=[<Phase N-1 orchestrator card>]` so they auto-promote. In **gated mode** (default), only Fase 1 starts in `ready`; Fases 2..N sit in `todo` until you promote them after each Phase N-1 GO.

```python
# Fase 1 — ready immediately
phase_1_task = kanban_create(
    title="FASE 1: <name from plan>",
    assignee="orchestrator",  # the orchestrator will fan-out T1.1..T1.5 internally
    body="""
Ejecutar Fase 1 del proyecto <name> según `plan_fases.md` (ruta: <path>).

Sub-grafo interno (siguiendo `devops:kanban-orchestrator` + `_SPEC.md` pattern):
- T1.1 code-builder: <sub-task 1 of fase 1>
- T1.2 code-builder: <sub-task 2 of fase 1> (paralelo a T1.1 si es independiente)
- T1.3 code-reviewer: parents=[T1.1, T1.2]  ← NUNCA omitir
- T1.4 test-writer: parents=[T1.1, T1.2, T1.3]
- T1.5 qa+Drive: parents=[T1.1, T1.2, T1.3, T1.4]

Entregable: <paste from plan_fases.md>
Criterios de salida: <paste from plan_fases.md>

NO avanzar a Fase 2 hasta que el usuario apruebe.
""",
    tenant=os.environ.get("HERMES_TENANT"),
)["task_id"]

# Fase 2..N — created with parents=[previous_phase] so they start in 'todo'
# and auto-promote to 'ready' when the previous phase reaches 'done'.
# The `parents` parameter IS the gating mechanism — no extra status flag needed.
previous_phase_task = phase_1_task  # Inicialización segura para evitar referencias erróneas

for i, fase in enumerate(plan_fases[1:], start=2):
    phase_task = kanban_create(
        title=f"FASE {i}: {fase['nombre']}",
        assignee="orchestrator",
        body=f"... mismo formato, con la dependencia explícita de Fase {i-1} ...",
        parents=[previous_phase_task],  # Encadenamiento directo de dependencias secuenciales
        tenant=os.environ.get("HERMES_TENANT"),
    )["task_id"]
    previous_phase_task = phase_task
```

**Critical:** only Fase 1 ends up in `ready`. The rest sit in `todo` with `parents=[previous_phase]`. The dispatcher auto-promotes them only when their parent reaches `done` — AND only after the user manually promotes them (or, if you trust the user enough, set the parent link to ALSO gate on user OK).

### Retry handling (added 2026-06-11, post-Mini-CRM QA)

When the orchestrator is creating Phase N tasks and detects this is a retry of a previous failed run (e.g. the same `_SPEC.md` was used before, or the workspace already has artifacts from `t_<id>/`):

1. **Before creating new T(N).1 / T(N).2 tasks**, check the workspace at `~/.hermes/kanban/workspaces/` for previous runs of the same phase. If artifacts exist (e.g. `backend/main.py` was already written):
   - Inspect them with `ls -la` or `wc -l`
   - If they look complete (not partial/broken), promote the previous task to `done` with a metadata note: `'recovered from retry, artifacts already present at <path>'`
   - Skip creating new T(N).1/T(N).2 cards
2. **Only create the cards that haven't been done yet** (typically: T2.5 reviewer, T3 tests, T4 qa).
3. **Document the retry recovery** in the task comment: `'Retry detected, recovered N artifacts from <previous_task_id>'`.

This prevents the dispatcher from re-running code-builder on already-written code (which wastes ~5 min per retry and burns tokens).

### Step 4 — Execute Fase 1 (the orchestrator does its fan-out)

The Fase 1 task's assignee is `orchestrator`. That orchestrator worker will:
1. Read `plan_fases.md` to understand Fase 1's sub-tasks.
2. Fan out T1.1..T1.5 per the standard `_SPEC.md` pattern.
3. Wait for all sub-tasks to complete.
4. Mark Fase 1 done with a summary that includes:
   - Links to Drive (if the project has a Drive folder)
   - Verification command output (pytest, browser test, etc.)
   - List of outputs/variables that Fase 2 will need

#### 4.1 Handoff contract (added 2026-06-11, post-Mini-CRM QA observation)

The LAST sub-task of each phase (typically T(N).5 = qa, or whoever delivers to Drive) **MUST** leave a structured handoff for the orchestrator before calling `kanban_complete`. Without this, the orchestrator has to go fishing for the deliverable in logs and Drive.

**Required handoff comment** (use `hermes kanban comment <task_id> --body "..."`):

```markdown
## Handoff: Fase N complete

**Status:** ✅ ready for Fase N+1 | ⚠️ ready with caveats | ❌ blocked

**Drive links:**
- ZIP: <webViewLink>
- Key files: <list of file IDs or links>

**Verification:**
- Tests: <N>/<N> passing
- Command: `<exact command to re-verify, e.g. cd backend && pytest -q>`

**Outputs for Fase N+1** (from plan_fases.md):
- <output 1: e.g. "User schema in backend/app/models.py, fields: id, email, password_hash, verified">
- <output 2: e.g. "API contracts at backend/app/schemas.py">
- <output 3: e.g. ".env.example with SMTP_PASS=PEGAR_AQUI placeholder">

**Caveats / known issues:**
- <any blocker or minor issue the next phase should know about>
```

**Why this matters:** the cron `kanban-completion-notifier` only fires on `status=done`. The handoff comment is the orchestrator's primary signal to know WHAT was delivered, WHERE it is, and WHAT the next phase needs. Without it, the orchestrator (and you) waste time digging through logs.

> **Post-2026-06-23 update:** the cron `kanban-completion-notifier` has been superseded by the idempotent handler `~/.hermes/handlers/on_sprint_closed.py`, which fires on the `sprint.closed` event (≥2 cards done in the same sprint) with dedup per sprint_id. Prefer the handler over re-creating cron jobs for completion detection (SOUL P-17 — Reactividad-Cero: PROHIBIDO agregar un cron para vigilar algo que tiene evento Kanban equivalente). See `devops:meta-orquestador-v2` §"Los 4 handlers idempotentes" for the full handler table.

**Failure mode if skipped:** the project will appear "done" in the Kanban but you (the user) will not know what was actually built. This is the "no one tells me it finished" symptom we observed on 2026-06-11. **The handoff comment is the fix.**

### 4.2 Atomic phase delivery (added 2026-06-11, Eisenhower Fase 2 user preference; reinforced 2026-06-17)

When the user explicitly says *"dame la fase completa, no deseo evaluar los parciales"* / *"quiero revisar la fase entera"* / *"ejecuta todo y me avisas al final"* / *"espero los resultados"* / *"no me pastorees"* / *"arranca todo"*, apply **atomic phase delivery** mode for the entire multi-phase cascade:

1. **Do NOT use `kanban_block` for sub-task issues** unless the issue is a hard blocker (security hole, missing dependency that prevents the chain from continuing). Minor issues get a comment and proceed — the T(N).5 (qa) task will surface them in the final report.
2. **Do NOT ping the user at sub-task boundaries** (T1 done, T2 done, etc.). The user only wants one notification at the end of each phase.
3. **Configure the dispatcher to stay quiet on intermediate `done` events.** Concretely: ensure each sub-task body does not include a "report when done" instruction that triggers an outbound message. The T(N).5 qa task is the only one that delivers the final summary.
4. **The T(N).5 handoff is the user-facing checkpoint.** When T(N).5 calls `kanban_complete` with the handoff comment, the gateway pings the user. That's their review point.
5. **Pre-create ALL phases with `parents=[previous_phase]`** in Step 3 — the dispatcher auto-promotes Phase N+1 when Phase N's T(N).5 returns `done`. No human gate between phases.
6. **If a sub-task fails hard** (e.g., code-builder hit the composite-risk guard, T2.5 blocked with a real blocker), then the orchestrator IS allowed to ping the user with a one-liner and the concrete decision needed ("T2.5 hit a known guard, retrying with compact body — proceeding"). This is not a partial-review ping; it's an exception that requires user input.

**Anti-pattern to avoid:** running a phase "atomically" by suppressing all status updates means the user has no visibility. Compromise: log progress in the Kanban DB (the user can query `hermes kanban list` if curious) but do NOT push messages to the user's chat until T(N).5 is `done`.
### When NOT to use atomic mode:

- The user's prompt implies iteration ("iterate on the design until I like it", "we'll review each step").
- The phase includes irreversible side effects (deploy to production, send real emails, post to public API).
- The user has been burned by silent failures and explicitly asked for more visibility.
- The project involves a dual-user topology where the orchestrator may need to intervene mid-flight (workers fail to write to the project's path) — gated mode gives the operator a chance to recover between phases.

**Default:** assume atomic mode when the user says "Fase N", "ejecuta la fase", "disparalo al Kanban", "dame la fase completa", or any of the explicit "no me pastorees" triggers. Default to incremental (gated) mode only when the user implies iteration or asks for visibility.

### 4.3 Design-first phases: wireframes → user approval → code (added 2026-06-18, Ebook Fase 3.0)

When the user explicitly asks for visual/UX work — wireframes, mockups, design system, paleta, componentes — **NEVER** fan out directly to `code-builder` writing production TSX. The user's exact words triggered this rule: *"Para garantizar la máxima calidad de la interfaz antes de escribir código frontend, quiero que diseñes primero los wireframes/mockups visuales de la plataforma."*

**The design-first pattern** decomposes a "Fase N: visual UI" into 3 atomic sub-fases:

1. **Fase N.0 — Diseño** (no código de producción): strategist escribe `plan_faseN_wireframes.md` con paleta de colores HEX/RGB/Tailwind class, catálogo de componentes reutilizables, y ASCII art detallado de cada vista (mobile + desktop). NO se escribe código todavía.
2. **Fase N.1 — Wireframes navegables** (HTML estático, no producción): code-builder convierte el plan a `wireframes/{vista}.html` con Tailwind CDN, navegador-abrible. Se montan en `/public/wireframes/` del server con un patch temporal al middleware para whitelist esa ruta. qa-visual captura screenshots 3 viewports × N vistas.
3. **Fase N.2 — Implementación real** (código de producción): SOLO después de que el usuario aprueba los wireframes. code-builder escribe los componentes reales (Next.js + Tailwind + lógica).

**Por qué este patrón**:

- El usuario ve y aprueba ANTES de invertir tiempo en código que tal vez no le guste.
- El "mockup" en `/public/wireframes/` se BORRA o reemplaza cuando se implemente la versión real.
- Permite iteración barata (cambiar una palabra en HTML es trivial vs. refactorizar un componente React).
- El patch al middleware debe marcarse con `// TEMP F<N>.0 — remove in F<N>.2` para que code-builder lo limpie después.

**Anti-pattern**: "Fan out directly to code-builder para que escriba la UI de Fase 3". Resultado: 30 min de código que el usuario tal vez no aprueba, y rehacerlo. Mejor 10 min de wireframes HTML + 5 min de aprobación + 25 min de código que sí se queda.

**Trigger phrases que activan este patrón**:

- *"diseña primero los wireframes"*
- *"mockups antes del código"*
- *"quiero ver la propuesta visual antes"*
- *"primero la interfaz"*
- *"preséntame el diseño antes de proceder"*

**NO activar** si el usuario dice solo "implementa la UI" o "haz la fase 3" sin énfasis en el diseño previo. En ese caso, ir directo a `kanban-orchestrator` con fan-out T1→T2.5→T3→T4 normales.

**Verified cost-benefit (2026-06-17, Ebook Fase 2.1):** the user said *"espero los resultados, no me pastorees"* once at kickoff. MentorIA ran all 3 phases of Fase 2 with 1 consolidated notification per phase (3 notifications total) instead of 15+ sub-task notifications. The user got clean GO/NO-GO signals at each phase boundary and never had to re-confirm.

### Step 5 — Human gate before Fase 2 (gated mode only; atomic mode skips this)

When the dispatcher pings you that Fase 1 is `done`, **DO NOT auto-promote Fase 2.** Show the user:

1. Summary of what Fase 1 delivered.
2. Verification artifacts (test pass count, Drive links, screenshots if any).
3. **Ask explicitly: "¿Apruebas Fase 2 o quieres ajustar el plan?"**

Three possible user responses:

- **"OK, dale Fase 2"** → you promote Fase 2 to `ready` (via `hermes kanban promote <task_id>` or by editing the task). The dispatcher picks it up.
- **"Hay un bug en X"** → you create a NEW task (or amend Fase 1) assigned back to the original code-builder/test-writer to fix. Fase 2 stays parked.
- **"Pausa"** → leave Fase 2 in `scheduled`. The system stays quiet.

**In atomic mode, this step is skipped entirely** — the orchestrator auto-creates Fase N+1 via parent links and the dispatcher auto-promotes when Fase N's T(N).5 returns `done`. The user is notified only at the consolidated handoff.

### Step 6 — Loop Fase 2..N

Repeat Steps 4-5 for each remaining phase. After each phase, the user gets a clear checkpoint.

### Rollback protocol: when Phase N finds a defect in Phase N-1

If a later phase discovers that an earlier phase has a defect (e.g., Fase 3 needs `User.email = String(255)` but Fase 1 defined it as `String(120)`), follow this protocol — do NOT silently patch the earlier phase:

1. **Do NOT modify Phase N-1 in secret.** The user already approved it. Silently changing approved work erodes trust.
2. **Create a Phase N-1.1 hotfix task** assigned to the original code-builder:
   - Title: `"HOTFIX: Fase N-1 — <defect description>"`
   - Body: `"Fase N detected that <X> is wrong. Fix <X> without breaking Fase N-1's existing tests. Update plan_fases.md 'Shared Contracts' section."`
   - Assignee: same code-builder profile that built Fase N-1
   - Parents: `[Phase N-1 task]` (gates on Fase N-1 being done)
3. **After the hotfix completes, create a Phase N-1.2 re-validation task** assigned to test-writer:
   - Runs Fase N-1's test suite + new regression tests for the fix
   - Parents: `[Phase N-1.1 hotfix]`
4. **Only after hotfix + re-validation pass, resume Phase N.**
5. **Update `plan_fases.md`** with the hotfix note under a new `## Incident log` section.
6. **Warn the user:** "Fase N detectó un defecto en Fase N-1. Creé un hotfix (T(N-1).1) y lo re-validé. ¿Procedo con Fase N o prefieres revisar?"

#### 6.1 Gating and Auto-recovery from 'review-required' blocks (added 2026-06-11, post-Eisenhower T1.3)

When a sub-task (such as test-writer or code-builder) discovers a bug in development and moves itself to `blocked` with a `review-required: <reason>` status:

1. **Establish Dependency Link:** When creating the hotfix task (or the review task to address it), the orchestrator or human **MUST** link the new fix task as a parent of the blocked task:
   `hermes kanban link <fix_task_id> <blocked_task_id>`
   *Why:* This ensures the Kanban engine recognizes the dependency DAG. Once the fix task is completed (`status=done`), the dispatcher will automatically unblock the child task and promote it to `ready`, triggering the agent to re-run and verify the fix natively.
2. **Out-of-band Fallback:** If the fix card was created without this parent dependency link, the dispatcher cannot auto-promote. The user or orchestrator must manually invoke recovery:
   `hermes kanban unblock <blocked_task_id>`
   This forces it back to `ready` for the daemon dispatcher to reclaim and re-execute.

### Step 7 — Final integration phase (if needed)

For HEAVY projects, the last phase is often **integration** — wiring everything together, full E2E tests, deployment scripts, documentation. This phase should explicitly include:
- Integration tests across phases (e.g. "user can register in Fase 1, login in Fase 2, see their dashboard in Fase 3, get the email from Fase 4")
- Final Drive upload with the complete project
- README.md at the project root that explains how to run/deploy

If `plan_fases.md` already has a Fase N dedicated to integration, great. If not, ADD it before executing Fase 1.

**Skill names in the strategist / orchestrator `body` MUST be in the target profile's skills dir (2026-06-18, Sprint F3.1, hard rule).** When you create the first card of a phase via `kanban_create` and pass `skills=[...]` with names that only exist in `~/.hermes/skills/devops/` but NOT in `~/.hermes/profiles/<assignee>/skills/devops/`, the dispatcher raises `ValueError: Unknown skill(s)` and the worker crashes 2 times. The whole phase stalls. Verified pattern: 4 crashes in 2 attempts for Sprint F3.1 (2026-06-18). The 3-step sync recipe and safe-default set `["agent-discipline", "kanban-worker"]` are documented in `devops:kanban-orchestrator` → `references/skill-resolution-dispatcher-bug.md`. Apply that recipe BEFORE creating the first card of any phase that uses specialist skills. **Do not assume the orchestrator's `kanban_create` call will auto-resolve skills** — it does not; the dispatcher's pre-spawn validator uses the assignee profile's home exclusively.

## Best practices baked in

1. **The `code-reviewer` eslabón is mandatory** in every sub-graph (T(N).3). This was the lesson from Quiniela Fase 1 (2026-06-10) — without it, code-builder blocks waiting for review and the orchestrator force-dones manually, bypassing real review. See `devops:hermes-orchestrator-system` → `references/kanban-cli-quirks.md` → "The shared _SPEC.md pattern".

2. **Use the shared `_SPEC.md` pattern** (NOT inline spec in every card body). The plan_fases.md becomes the master spec; each Kanban card body starts with `LEER plan en <path>`.

3. **Each phase must have machine-verifiable acceptance criteria.** "It works" is not a criterion. "37/38 pytest passing" is.

4. **Each phase must list its output variables** that the next phase will need. This prevents "Fase 3 needs X from Fase 1 but we didn't document where X lives" syndrome.

5. **The strategist is async.** Don't expect a real-time conversation. Spawn → wait 2-5 min → review. If iterating, use `kanban comment` to feed feedback.

6. **Trust boundaries:**
   - Strategist designs — does NOT execute.
   - Orchestrator routes — does NOT execute code.
   - Code-builder executes — does NOT design.
   - Code-reviewer reviews — does NOT execute code.
   - Test-writer tests — does NOT design features.
   - QA validates end-to-end — does NOT fix.

7. **Cost awareness:** each phase = 5-7 sub-tasks × ~5 min each = 30-50 min per phase. A heavy project with 4 phases = 2-3 hours of total enjambre time. Add buffer for retries (Quiniela Fase 1 had 5 retry runs across 4 tasks; budget for similar). The 2026-06-17 Ebook session burned ~3 hours for Fase 2.1 (5 sub-tasks + 3 recovery interventions from dual-user boundary) — budget dual-user projects at 1.5x normal time.

8. **Workspace isolation and shared file contracts:**
   - If phases run in **separate workspaces** (scratch), they MUST NOT modify the same file. Each phase writes to its own directory (e.g., `fase1/`, `fase2/`). The final integration phase merges them.
   - If phases run in separate workspaces but depend on shared outputs, the starting sub-task of Phase N (typically T(N).1) **MUST** copy the final version of the files listed in `Shared Files` from Phase N-1's workspace before making edits.
   - If phases share a **single workspace** (`dir:` or `worktree`), the `plan_fases.md` MUST include a `## Shared Files` section listing every file touched by more than one phase:

     ```
     ## Shared Files
     | File | Phase 1 writes | Phase 2 reads | Phase 3 modifies | Merge strategy |
     |---|---|---|---|---|
     | `requirements.txt` | ✅ adds deps | ✅ reads | ✅ adds more deps | Append-only; Phase N appends, never removes |
     | `config.yaml` | ✅ creates schema | - | ✅ adds sections | YAML merge by key; Phase N only adds new top-level keys |
     | `db/models.py` | ✅ defines User, Session | ✅ reads | ✅ adds Payment | Python import; no line overlap allowed |
     ```

   - The integration phase (Step 7) MUST diff the shared files against the version from Fase 1 and flag any conflicts.

## Pitfalls

**Strategist pre-creating wave/phase cards creates duplicates (Sprint 3 Portal IA, 2026-07-09).**
During Sprint 3 FASE 0, the strategist pre-created 15 Kanban cards for all 4 waves — complete with parent links creating a full DAG. When the orchestrator later created Wave 2 cards (after Wave 1 completed), duplicate cards appeared for Waves 2-4. The dispatcher couldn't distinguish canonical cards from strategist pre-creations, and workers dispatched to the wrong card operated on the strategist's scratch workspace instead of the real repo.

**Root cause:** The strategist was tasked to "produce a plan" but its toolset included `kanban_create`, so it created real Kanban cards alongside the plan file.

**Prevention:** The strategist's task body MUST explicitly forbid creating Kanban cards. Add to the strategist prompt: *"NO crees tarjetas Kanban. NO llames a kanban_create. Escribe SOLO el archivo plan_fases.md o plan_sprint3_waves.md. El orquestador creará las tarjetas UNA FASE/WAVE A LA VEZ."* This is documented in `devops:kanban-orchestrator` → `references/incremental-wave-creation-2026-07-09.md`.

**Recovery (if duplicates already exist):** Comment on the duplicate cards with `SUPERSEDED — usar card <canonical_id>` and block them. The dispatcher will skip blocked cards. Do NOT archive them until the canonical cards complete (archiving removes dependency traces).

**Incremental wave creation within a phase (Sprint 3 Portal IA, 2026-07-09).**
Even within a single phase (Sprint 3 = 4 waves), creating cards ONE WAVE AT A TIME is safer than pre-creating all sub-tasks. Pattern:
```
Wave 1 created → dispatches → Wave 1 completes → create Wave 2 cards → dispatch → ...
```
This prevents the strategist vs orchestrator card conflict and keeps the board clean. The plan file (`plan_sprint3_waves.md`) serves as the source of truth; the orchestrator translates each wave's section into Kanban cards after the previous wave lands.

**DB migration without Alembic (Sprint 3 Portal IA, 2026-07-09).**
When a worker adds a new Column to an ORM model but the project has no Alembic setup, the UPDATE statement fails with `no such column` at runtime. Solution (applied 2x in Sprint 3): execute ALTER TABLE directly after the Column definition:

```python
# In the same run that adds the column
import sqlite3
conn = sqlite3.connect("path/to/db.sqlite")
conn.execute("ALTER TABLE tablename ADD COLUMN colname VARCHAR(50)")
conn.commit()
conn.close()
```

**When:** (a) Column added to ORM model, (b) DB lacks the column, (c) no alembic/ directory exists. **Risk:** Only for dev/staging envs. New column will be NULL for existing rows (nullable=True).

**Over-decomposition into too many phases.** If the user said "build a small thing", do NOT spawn the strategist to design 4 phases. Use `kanban-orchestrator` directly. The strategist is expensive (DeepSeek V4-Pro is a paid reasoning model); reserve it for genuinely complex problems.

**Under-decomposition into one mega-phase.** Conversely, "build me a SaaS" is NOT one phase. If your plan_fases.md has only Fase 1 with 12 sub-tasks, you missed the point. Sub-tasks-per-phase should be ≤ 7. More than that = split.

**Auto-execution without user approval.** The most common failure mode: the plan looks good, you assume the user is happy, you promote Fase 2 to ready. STOP. Always wait for explicit OK — UNLESS atomic mode is active (per the user's explicit request). Atomic mode skips this gate.

**Forgetting the integration phase.** Each individual phase passes its own tests, but the whole project can fail at integration (e.g. Fase 1's API contract drifted from what Fase 3 assumed). Always reserve the LAST phase for cross-phase integration testing.

**Strategist design not aligned with available profiles.** If the strategist proposes "use the `kubernetes-expert` profile" but your system only has `orchestrator` and `code-builder`, the dispatcher will silently fail. After the strategist returns the plan, VALIDATE that every assignee mentioned exists via `hermes profile list`. If not, ask the user to create the missing profile or use an existing substitute.

**Variable drift between phases.** Fase 1 defines `User.email = String(120)`. Fase 3 needs `User.email` to be `String(255)` and changes the schema. Now Fase 1's tests are broken. **Mitigation:** plan_fases.md must include the canonical schema in a "Shared Contracts" section. Every phase that touches the schema MUST update the plan, and a kanban comment on the previous phase warns the team.

**Dual-user boundary not addressed in the plan (added 2026-06-17, hard rule).** If the project spans multiple users and the plan does NOT include a "Topología de instalaciones" section with PUID/PGID, setgid bits, and dual-user chown commands, the code-builder cards will fail at write time and burn 30+ minutes per card in recovery. Add the section to the strategist's prompt (see Step 1) BEFORE generating the plan. The 2026-06-17 Ebook plan_fases.md included the section completely and saved 1+ hour of recovery work compared to a plan without it.

**Sprint vs Fase vocabulary mismatch (added 2026-06-17, Ebook confusion).** When the user uses "Sprint N" and the project uses "Fase N", they may not be equivalent. Ask in Step 2 (above) before creating cards. Once confirmed, mirror the user's vocabulary in all responses.

**Missing ports doc for projects with external services (added 2026-06-17, user request).** The user explicitly asked: *"Cuando valla a usar puertos? Asegurare que no estén ocupados. Documéntalos."* Any phase that adds a new service MUST have a `Puertos-Fase-<N>.md` referenced in every code-builder card body. Without this, code-builder may try to bind a port already taken (e.g. :6379 for Redis), causing 10+ minutes of debugging.

**Budget exhaustion on a single phase.** Quiniela Fase 1 had 4 sub-tasks, 2 of which timed out at `max_iterations: 25` before being able to call `kanban_complete`. The code was written but the worker couldn't report. **Mitigation:** all profiles in this machine already have `max_turns: 50` and `max_iterations: 50` (verified 2026-06-11). If a task still times out, validate the workspace directly (files exist) and call `hermes kanban complete` manually with the metadata. The 2026-06-17 Ebook session applied this 3 times in a single phase (T1, T2.5, T3 all timed out and required recovery).

### Quality gate: "no minor observation is acceptable" (added 2026-06-12, reinforced 2026-06-13)

The user's hard rule (literal quote, 2026-06-12): *"2 observaciones menores, aunque sean menores. Debemos pedir corregirlos, la calidad por delante."*

Applied to multi-phase work, this means:

1. **Code-reviewer observations marked "no bloqueante" / "cosmetic" / "minor"** are NOT exempt from the chain. Treat them exactly like a "bloqueante" observation: re-open the code-builder task, fix, and re-review.
2. **Quality bar is 10/10 on the checklist before merging.** "Suficiente" at 9/10 = no.
3. **The user is the 4th eye.** Even when code-reviewer, test-writer, and qa all sign off, present the final result to the user with the relevant screenshots / outputs / numbers and let them certify. Three automation layers can miss what the user's eyes catch (lesson from Eisenhower Fase 1: 3 visual issues that only the user opened the app to find).
4. **4-eyes validation in M3 itself (mentor) is mandatory** for non-trivial work. When a worker claims "10/10", DO NOT auto-trust — re-validate by reading the artifact (screenshot, JSON, log) yourself. This is what caught the SKILL.md timestamp inconsistency in the 2026-06-13 QV close-out.
5. **Máxima de calidad + cobertura máxima (added 2026-06-15, reinforced 2026-06-17):** the user said *"no te detengas hasta que lo hayas hecho, que recuerdes hacer los seguimientos. Ya se solucionó? Recuerda tu máxima de calidad."* This means after a multi-card cascade, run a final cross-check card (QA profile) that re-runs the FULL original acceptance criteria against the runtime — not just the few flows the cascade happened to touch. The 2026-06-17 Ebook QA Cobertura Maxima card ran 25/25 flows and found the regression that the in-cascade QA had missed.

**Anti-pattern:** "code-builder passed, code-reviewer approved, qa green → ship" without re-validation. Even with three green lights, the orchestrator (M3) should re-read the key output once. This caught the SKILL.md YAML bug in 2026-06-13 that crashed dispatch for hours.

### Patch-before-build (added 2026-06-12, reinforced 2026-06-13)

If you discover a bug, quirk, or gap in a skill during phase execution, **STOP the project**, patch the skill in `~/.hermes/skills/...` (or via the enjambre), and then resume. Don't keep building on a broken foundation.

Concretely:
- A skill returns unexpected behavior (e.g., `send_email_attachments.py` silently drops CC) → patch the skill, write a test, run the test, then resume the project.
- A pattern is repeated across 2+ phases (e.g., "every QA task needs to write a Markdown report to Drive") → codify it in the skill as a recipe, not as ad-hoc instructions in each task body.
- The same workaround was applied 3+ times → it's a skill, not a one-off. Save it.

**Anti-pattern:** "I'll patch the skill later, let's keep building." The same bug will re-emerge in Fase 3 and waste 30+ min. Patch now, ship faster.

## Profile requirements (for THIS machine, verified 2026-06-11)

| Profile used | Must exist | Notes |
|---|---|---|
| `strategist` | ✅ yes | DeepSeek V4-Pro — designs phases |
| `orchestrator` | ✅ yes | M3 — routes sub-tasks |
| `code-builder` | ✅ yes | DeepSeek V4-Pro — writes code |
| `code-reviewer` | ✅ yes | DeepSeek V4-Flash — mandatory review gate |
| `test-writer` | ✅ yes | DeepSeek V4-Flash — writes tests |
| `qa` | ✅ yes | DeepSeek V4-Flash — validates E2E |
| `researcher` | optional | for spikes during phase design |
| `maintainer` | optional | for repo-level operations |
| `ops-watch` | optional | for environment snapshot before multi-service phases |

If any required profile is missing, this skill fails gracefully — but you (the orchestrator) must tell the user "profile X doesn't exist; create it first or use a substitute".

## Real-world precedent

**Quiniela Mundial 2026 Fase 1** (2026-06-10, 20 tasks completed, 37/38 tests passing):

- Single phase (Fase 1) executed by Antigravity + M3.
- 4 sub-tasks: T1 backend, T2 frontend, T3 tests, T4 qa+Drive.
- **Code-reviewer eslabón was MISSING** — code-builder blocked T2 with `review-required` for 39 min and no one picked it up. The orchestrator force-done manually, bypassing review.
- This skill is the post-mortem answer: every phase now has the mandatory T(N).3 code-reviewer step.

**Ebook Fase 2.1 (2026-06-17, in progress)** — the canonical case for atomic mode + dual-user pattern + ports doc. The user said *"espero los resultados, no me pastorees, arranca todo hoy"*. MentorIA:
1. Step 0: ran `ss -tlnp` and created `Puertos-Fase-2.md` documenting :3005/:6379 in use and zero new ports needed.
2. Step 1: spawned strategist with the Topología section in the prompt. Strategist filled in PUID/PGID/setgid details.
3. Step 2: confirmed atomic mode with the user in one line.
4. Step 3: pre-created 3 phases with parent links.
5. Step 4: Fase 2.1 ran end-to-end. 3 of 5 cards hit the dual-user boundary; recovery via `/tmp/finish_t<N>.py` worked. Final QA: 12/12 PASS.

If you used THIS skill on Quiniela, the user's original request would have been:
1. Strategist detects: 1 phase is enough for Fase 1 only (since Antigravity already did the decomposition).
2. The fan-out would have included T2.5 code-reviewer between T2 and T3.
3. T2.5 would have unblocked T2 in 2-5 min instead of 39.

## Annotated example: Proyecto "Mini-CRM" end-to-end

**User request:** "Quiero un mini-CRM para follow-ups de ventas: auth, dashboard con pipeline Kanban, email automation, y un panel de analytics."

**Step 0 — Classify:** Heavy (4 dominios: auth, dashboard, email, analytics). 4 fases.

**Step 1 — Strategist produces `plan_fases.md`:**
- Fase 1: Auth + DB schema (crítica, sin esto no hay nada)
- Fase 2: Dashboard + pipeline Kanban
- Fase 3: Email automation (SendGrid/Mailgun)
- Fase 4: Analytics panel + integración final + deploy

**Step 2 — User approves:** "OK, dale Fase 1, pero usa PostgreSQL no SQLite."

**Step 3 — Translate to Kanban:**
- `t_aaa`: FASE 1: Auth + DB (assignee: orchestrator, status: ready)
- `t_bbb`: FASE 2: Dashboard (assignee: orchestrator, parents: [t_aaa])
- `t_ccc`: FASE 3: Email (assignee: orchestrator, parents: [t_bbb])
- `t_ddd`: FASE 4: Analytics + Integración (assignee: orchestrator, parents: [t_ccc])

**Step 4 — Fase 1 executes:**
- Orchestrator fans out T1.1 (backend auth), T1.2 (DB migrations), T1.3 (code-reviewer), T1.4 (tests auth), T1.5 (qa)
- 34 min, all 22 tests pass, Drive link: `<url>`
- Orchestrator marks Fase 1 done with summary + metadata

**Step 5 — Human gate:** "¿Apruebas Fase 2? Dashboard listo para empezar."
User: "Sí, dale."

**Fase 2, 3, 4 repeat the pattern.**
Total: 4 fases × ~35 min = 2h 20min de enjambre.

## Event-driven architecture (post-2026-06-23 refactor)

> **Context:** the enjambre was refactored on 2026-06-23 after the "7h silenciosas" incident (22-Jun 20:59 → 23-Jun 04:00). Three root causes addressed: (1) antipatrón "cron por cada falla" — 26 crons reduced to 23 with 4 idempotent handlers; (2) Kanban event bus subutilized — `task_events` now feed handlers; (3) cron↔Telegram coupling without circuit breaker — script-backed pattern eliminates truncation. See `devops:meta-orquestador-v2` for the full canonical procedure.

### The 4 idempotent handlers

These handlers listen to `task_events` and fire automatically — NO need to create cron jobs for these signals (SOUL P-17 — Reactividad-Cero):

| Handler | Path | Trigger | Action |
|---|---|---|---|
| `on_sprint_closed.py` | `~/.hermes/handlers/on_sprint_closed.py` | sprint X.Y cerrado (≥2 cards done) | Notifies closure with summary + suggests updating `active_plan.json`. Dedup per sprint_id. |
| `on_card_stuck.py` | `~/.hermes/handlers/on_card_stuck.py` | card blocked >15min with cf≥1 | Applies R-2 auto-recovery if code verified on disk, escalates if not. Dedup per card_id. |
| `on_dispatcher_idle.py` | `~/.hermes/handlers/on_dispatcher_idle.py` | dispatcher idle >2h with cards stuck | Proactive user check-in, circuit breaker 1/24h via `/tmp/handler-dispatcher-idle-notified`. |
| `on_memory_pressure.py` | `~/.hermes/handlers/on_memory_pressure.py` | MEMORY.md >85% | Suggests archiving (Nivel 2, requires user OK). |

### SOUL rules governing multi-phase work (P-16, P-17, P-18)

These 3 immutable rules were added to SOUL on 2026-06-23 and apply to multi-phase orchestration:

- **P-16 (Sprint-Cerrado)**: When receiving `sprint.closed` (handler `on_sprint_closed.py`), MUST certify against `~/.hermes/state/active_plan.json` BEFORE accepting the next sprint. Drift >24h between plan and reality → escalate to user (Nivel 2). This applies at every phase boundary in a multi-phase project.
- **P-17 (Reactividad-Cero)**: PROHIBIDO adding a cron job to monitor something that has a Kanban event equivalent (`task_events`, status changes). Decision rule: does a card or event already emit the signal? → idempotent handler. Does it not? → justify the cron in 1 line in `~/tmsve-plans/meta/decisions/`. Script-backed pattern mandatory: the script decides exit 0/1, the LLM agent only drafts.
- **P-18 (Check-in-Usuario)**: If the dispatcher detects 0 changes in kanban.db for >2h AND there are `in_progress` or `running` cards with stale heartbeat → notify the user ONCE PER DAY (circuit breaker 1/24h). No more "7h silent" incidents during multi-phase execution.

### Script-backed pattern (mandatory post-refactor)

When a cron job is justified (no Kanban event equivalent exists), use the script-backed pattern: the script decides exit 0/1, and the LLM agent only redrafts the message. This eliminates the antipatrón where the LLM cron truncates responses by hitting max_tokens. See `devops:enjambre-autogestion` §"Patrón script-backed" for implementation details.

## Related skills (load order when needed)

0. `devops:meta-orquestador-v2` — the CANONICAL enjambre procedure manual post-2026-06-23. Load FIRST for the full operating manual (9-step procedure, 4 handlers, SOUL P-16/P-17/P-18, script-backed pattern). This skill (multi-phase-orchestrator) is a specialization for multi-phase decomposition; meta-orquestador-v2 is the general enjambre operations source.
1. `devops:kanban-orchestrator` — the engine for executing ONE phase (fan-out, `_SPEC.md` pattern). Contains the dual-user worker pattern pitfall.
2. `devops:hermes-orchestrator-system` → `references/kanban-cli-quirks.md` — the quirks + `_SPEC.md` pattern doc
3. `devops:kanban-worker` — what each worker does when spawned
4. `user-communication-rules` — ALWAYS load first to remember Jesús's style (directo, sin fluff, OK-textual)

## Quick checklist before starting a multi-phase project

- [ ] User's prompt is >500 words OR explicitly asks for phasing
- [ ] `hermes profile list` shows `strategist`, `orchestrator`, `code-builder`, `code-reviewer`, `test-writer`, `qa`
- [ ] Workspace path for the project is decided
- [ ] Drive folder for the project is decided (and ID captured if existing)
- [ ] You have a clear answer to "what size is this project?" (liviano/medio/heavy)
- [ ] User has been told: "voy a invocar al estratega DeepSeek para diseñar las fases, dame 2-5 min"
- [ ] After strategist returns, plan is shown to user BEFORE any execution
- [ ] **Ports doc created (`Puertos-Fase-1.md` or similar) if any phase introduces new services** (added 2026-06-17)
- [ ] **Dual-user topology addressed in the plan** if project spans multiple users (added 2026-06-17)
- [ ] **Sprint vs Fase terminology clarified** with the user (added 2026-06-17)
- [ ] **Atomic mode confirmed** if the user said "no me pastorees" / "espero los resultados" (added 2026-06-17)
- [ ] After each phase completes, user is asked for OK before next phase (skipped in atomic mode)
- [ ] `hermes config get kanban.dispatch_stale_timeout_seconds` is ≤ 300 (5 min). If 14400 (default), run `hermes config set kanban.dispatch_stale_timeout_seconds 120` to prevent zombie workers blocking the entire phase chain for 4 hours.

## Cancelling a multi-phase project

If the user abandons the project mid-flight:

1. Archive all remaining phase tasks (Fase 2..N) with `hermes kanban archive <task_id>`.
2. Comment on the last completed phase task: `"Proyecto cancelado por el usuario el <fecha>."`
3. Move `plan_fases.md` to a `cancelled/` subfolder in Drive with a note.
4. If the workspace is a `dir:` or `worktree`, leave it as-is (the user may want the partial output). If `scratch`, it will be GC'd automatically.

## Support files

- `references/atomic-mode-cost-benefit.md` — when to choose atomic mode, what it costs in observability, what it saves in user attention. Includes the 2026-06-17 Ebook verification.
