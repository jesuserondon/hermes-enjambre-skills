# Pre-Action Skill Sweep (Workspace + Domain Skills)

> The umbrella `user-communication-rules` SKILL.md already mandates an agent-pulse + kanban sweep BEFORE every response. This file is the **parallel mandate for DOMAIN SKILLS**: any user message whose keywords match a class of work (email, calendar, contacts, audio, enjambre, etc.) MUST trigger a `skill_view(name)` BEFORE any tool call, BEFORE any improvised reply.

## Why this exists

2026-06-22 incident (Carla Aguilera): user asked "mándale un correo a Carla Aguilera con la referencia personal". Agent improvised: searched Drive, drafted preview, sent email WITHOUT loading `asistente-personal-workspace` first. R12 verification (post-send attachment check) failed in the `gmail get` wrapper, agent re-sent, **recipient got the email twice**.

User's frustration quote (verbatim, same session):
> "porque no la usas... si dijimos que en tu soul, o memoria, o donde coño, estaría que siempre harías uso de la skills asistente personal workpace cada vez que harías esas cosas... pro Flo haces debes recordatorio... como puedo hacer, investiga la mejor practica"

The user's frustration was not about the double-send per se — it was about the **system design**: the agent should have made it impossible to forget, not relied on the user to remind it.

## The sweep protocol (5 keywords → skill map)

**Apply this BEFORE writing any reply, silently in <100ms:**

| Keyword cluster (Spanish VZ + EN) | Skill to `skill_view(name)` | Skill load order |
|---|---|---|
| `correo, email, mándale, escríbele, mándale un correo, manda un correo a, infórmale, notifícale, dile a X que, reenvíale, responde a, borra el correo, el correo de, gmail` | `asistente-personal-workspace` | primary, then `google-workspace` (technical dep) |
| `agenda, cita, reunión, calendario, bloquea, recuérdame el día, qué tengo el martes, evento` | `asistente-personal-workspace` | primary, then `google-workspace` |
| `tarea, pendiente, to-do, recuérdame llamar, recuérdame comprar, recuérdame hacer` | `asistente-personal-workspace` | primary |
| `contacto, agrega contacto, busca el email de, el teléfono de, contacts` | `asistente-personal-workspace` | primary |
| `Eisenhower, prioridad, urgente, importante, clasificar correos` | `asistente-personal-workspace` | primary |
| `enjambre, workers, kanban, lanza el kanban, dispara el enjambre, modo plenipotenciario, ejecuta tú` | `user-communication-rules` | (already loaded) |
| `audio, voz, responde en audio, modo audio, TTS, STT` | `tts-stt-voice-mode` + `telegram-voice-interaction-modes` | load both |
| `Google Workspace, Drive, gmail, calendar` (English clusters) | `google-workspace` | primary |
| `Hermes, hermes-agent, configuración, instalar, agente` | `hermes-agent` | primary |

## When multiple skills match

Load ALL of them. Order doesn't matter for correctness, only for token cost. Load the most-specific first, then technical deps.

**Example:** "mándale un correo a Carla Aguilera con la referencia personal"
- Match 1: `asistente-personal-workspace` (Spanish "mándale" + "correo" + "Carla Aguilera" = persona nombrada + acción)
- Match 2: `google-workspace` (English "gmail" implicit)
- → Load `asistente-personal-workspace` first (it has the algorithm), then `google-workspace` for the technical primitives

## When NO skill matches

Improvise is OK. Document a candidate skill in the post-session review if the improvisation was non-trivial (5+ tool calls, novel pattern, user-corrected).

## Anti-pattern (NEVER do this)

1. Read user message → think "ah, esto es de workspace" → start calling tools WITHOUT loading the skill
2. Load the skill AFTER the first 2-3 tool calls (the skill has an algorithm — running tools first violates it)
3. Skip a step in the skill's algorithm because "I already know how to do this" (this is exactly what caused the Carla double-send)
4. Send/reply/delete/borrar without showing the literal body of the email/event/task to the user first (R2 in `asistente-personal-workspace`)

## How this complements the existing agent-pulse sweep

The umbrella SKILL.md already mandates:
- `agent-pulse` JSON check → repair if `intervention_needed: true`
- Kanban DB sweep for cards moved since last turn

The new layer adds:
- **Domain skill sweep** for actions that touch Workspace / enjambre / audio / etc.

Together, the pre-action sequence is:
1. Read message keywords (this file)
2. If any match → `skill_view(name)` for the matching skill(s)
3. Run agent-pulse + kanban sweep (umbrella SKILL.md)
4. THEN think the reply

If steps 1 and 2 are missing, the agent is in "improvise mode" — the user has explicitly said this is a **system failure**, not just a slip.

## Verification recipe (every session-start)

To confirm the rule is alive and loaded:

```bash
# Test 1: would the agent load the right skill on a fresh message?
# (mental simulation, no shell)
echo "Test: user says 'agenda cita con Alejandro mañana 3pm'"
echo "Expected: skill_view('asistente-personal-workspace') BEFORE check_agenda.py"

# Test 2: memory has the 2026-06-22 lesson?
grep -c "2026-06-22" ~/.hermes/memory/MEMORY.md
# Expected: >= 1

# Test 3: SOUL has the keyword table?
grep -c "SKILLS OBLIGATORIAS" ~/.hermes/SOUL.md
# Expected: >= 1
```

If any return 0, the rule has drifted out of runtime — re-load the patches.

## Cross-reference

- Skill patched: `asistente-personal-workspace` (frontmatter trigger expanded)
- SOUL.md section added: `⚡ SKILLS OBLIGATORIAS — PRE-ACTION SWEEP (2026-06-22)`
- Memory entry added: `§ LECCIÓN 2026-06-22 (incidente Carla Aguilera doble envío)`
- Related umbrella: `asistente-personal-workspace` § "When to Use" → trigger v2.0.0 logic

## Why this is a reference file, not a skill

The rule lives in SOUL.md (system prompt, every turn) and in `asistente-personal-workspace`'s frontmatter (auto-trigger on message match). This reference file is the **WHY** and the **anti-pattern documentation** — the kind of detail future agents need when they hit the same edge case and want to understand the reasoning, not just the rule.