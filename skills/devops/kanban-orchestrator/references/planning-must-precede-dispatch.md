# Planning Must Precede Dispatch (2026-06-18 user correction)

## The user correction (verbatim)

User: *"dame la direcion donde esta el archivo o diseñalo tu, donde estan cada uno de los paso sde la planficoin"*

Translation: "give me the location of the file or design it yourself, where are each of the planning steps"

Then later, after I had dispatched the orchestrator WITHOUT showing the plan first: *"deten el enjambre con la planificiaon viaja.. no hagas la planificaion viaja"*

Translation: "stop the enjambre with the live planning.. don't do the live planning"

## What I did wrong (2026-06-18, Sprint F3.3)

When the user asked me to design Sprint F3.3 (admin page + Header Link + 4 endpoints) with the 4 specific lineamiento, I:

1. Wrote the body to `/tmp/f33_admin_body.md` (correct)
2. Called `hermes kanban create --assignee orchestrator --skill ...` (WRONG — should have shown user first)
3. Called `hermes kanban dispatch --max 1` (WRONG — definitely should have shown user first)
4. THEN sent a chat message saying "sprint dispatched, here's what the orchestrator should do"

This violated the user's explicit preference for: **show the plan as a file FIRST, get explicit OK SECOND, dispatch THIRD**.

## The correct pattern

When the user asks "where is the plan" or "design the plan for me to approve":

```bash
# STEP 1: Write the full plan to a stable markdown file
cat > /home/mentoria/workspace/Sprint-X.Y-NAME-PLAN.md << 'EOF'
# Sprint X.Y — NAME
## Contexto
...

## Lineamientos del usuario (verbatim)
1. ...
2. ...

## Cards planeadas
| # | Card | Asignee | Qué hace |
|---|---|---|---|
| T1 | code-builder | ... |
| T2 | code-builder | ... |
| T2.5 | code-reviewer | ... |
| T3 | test-writer | ... |
| T4 | qa | ... |
| T4' | qa-visual | ... |

## Datos verificados en disco
- paths reales: ls, find
- credenciales reales: sqlite + curl
- schema: cat prisma/schema.prisma

## Skills aplicadas
- kanban-orchestrator
- multi-phase-orchestrator
- agent-discipline
- (NO playwright-ui-qa — bug del dispatcher)

## Criterios de salida
- [ ] ...
- [ ] ...
EOF

# STEP 2: Show the user a summary
echo "Plan guardado en /home/mentoria/workspace/Sprint-X.Y-NAME-PLAN.md"
echo "Total cards: 6 (T1+T2 paralelas → T2.5 → T3 → T4 → T4')"
echo "Lineamientos validados: 4/4"
echo "Esperando tu OK para despachar..."

# STEP 3: WAIT for explicit OK (👍/👌/✅/procede)
# (do nothing here — just respond to the user and wait)

# STEP 4 (only after OK):
hermes kanban create \
  --assignee orchestrator \
  --body "$(cat /tmp/sprint_body.md)" \
  ...
hermes kanban dispatch --max 1
```

## Anti-pattern (what I did)

```bash
# WRONG: I dispatched BEFORE showing the plan
hermes kanban create ...        # step that should come AFTER user OK
hermes kanban dispatch --max 1  # step that should come AFTER user OK
echo "Sprint dispatched, here's the plan..."  # too late
```

## When this rule applies

- User asks "dame la plan" / "where is the plan" / "design it for me to approve" / "muéstrame antes de ejecutar"
- Phase is complex (5+ sub-tasks, multi-day)
- User has expressed a preference for being shown plans before execution (R-12 of agent-discipline)
- The action is reversible (can stop the orchestrator mid-flight) but expensive to undo (worker's already written code)

## When this rule does NOT apply

- User explicitly says "ejecuta sin preguntar" / "atomico" / "no me pastorees" (atomic mode per multi-phase-orchestrator skill)
- The action is a single 1-line patch (Nivel 0/1 mechanical)
- User has already approved the plan in a previous turn
- The user is correcting a specific error and the fix is obvious

## Atomic mode exception

The user can opt out of this rule by setting atomic mode. When atomic mode is on:

- The user wants ONE consolidated notification at the end of the sprint
- Intermediate dispatch decisions are silent
- The "show plan first, get OK, then dispatch" pattern is replaced by "dispatch, monitor, report final"

Default: ask first. Only go atomic when the user explicitly invokes it.

## Recovery when this rule is violated

If you accidentally dispatched without showing the plan, the recovery is:

1. Block the running card immediately (Nivel 0/1 calle, no user approval needed because it's reversible)
2. Show the user the full plan
3. Ask for OK
4. If user OKs → unblock the card
5. If user says "stop, redo" → archive the card and start fresh

```bash
# 1. Block the live card
hermes kanban block <card_id> "Pausa preventiva — usuario quiere ver plan antes de continuar"

# 2. Show plan in chat
echo "Plan que se está ejecutando:"
cat /home/mentoria/workspace/Sprint-X.Y-NAME-PLAN.md

# 3. Wait for OK
# (no command here)

# 4. If OK: unblock
hermes kanban unblock <card_id>

# 5. If not OK: archive + create new
hermes kanban archive <card_id>
# ...create new card with corrected plan...
```

This is the inverse of R-12 (silent operational mode during workstream). When the user asks for a plan in writing, you produce it visibly.