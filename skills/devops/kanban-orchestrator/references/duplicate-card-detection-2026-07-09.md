# Duplicate Card Detection: Strategist Pre-created Cards

**Date:** 2026-07-09
**Session:** Sprint 3 FASE 0 → Wave 2 dispatch
**Task:** `t_d4760256` (FASE 0), `t_a1bd8295`/`t_2831c8a3` (W2-CB duplicates)

## What happened

The strategist profile, during FASE 0 decomposition for Sprint 3, pre-created ALL Kanban cards for Waves 1-4 as children of the FASE 0 task. This is a normal part of the strategist's role — it writes the plan AND creates the card structure.

However, the orchestrator later created NEW Wave 2 cards (after Wave 1 completed), not realizing the strategist had already created equivalent cards. Result: two parallel dependency chains for the same work.

- **Strategist's chain:** `t_6706dbca` (W1-TEST strategist) → `t_a1bd8295` (W2-CB strategist) → `t_01769fca` (W2-REVIEW strategist) → `t_0128c18b` (W2-TEST strategist)
- **Orchestrator's chain:** `t_8027f996` (W1-TEST orchestrator) → `t_2831c8a3` (W2-CB orchestrator) → `t_605dfb0e` (W2-REVIEW orchestrator) → `t_6158a0bd` (W2-TEST orchestrator)

## Why it happens

The strategist's decomposition flow includes:
1. Read source files and plan
2. Write `plan_sprintN_waves.md`
3. **Pre-create Kanban cards** for all waves as part of the plan artifact

The orchestrator's flow is:
1. Wait for Wave N-1 to complete
2. Create cards for Wave N using `kanban_create` with proper parents
3. The cards land in `ready` (if parents are done) or `todo` (if parents are pending)

When both flows operate on the same sprint, duplicates are inevitable — unless the orchestrator checks for pre-existing cards first.

## Detection

### Pre-creation check (before creating Wave N cards)

```python
# List existing cards by assignee and status
existing_todo = kanban_list(assignee="code-builder", status="todo")
existing_ready = kanban_list(assignee="code-builder", status="ready")

# Check titles for overlap
for card in existing_todo.get("tasks", []) + existing_ready.get("tasks", []):
    if "T19" in card["title"] or "T20" in card["title"]:
        print(f"WARNING: Found pre-existing card with same scope:\n"
              f"  ID: {card['id']}, Title: {card['title']}")
```

### Post-hoc detection (after creating duplicates)

1. `kanban_list(assignee="code-builder")` shows two cards with similar titles
2. One is in `ready` (orchestrator's, no parent block), the other in `todo` (strategist's, waiting on strategist's W1-TEST)
3. The strategist's chain has `workspace_path` pointing to the strategist's FASE 0 workspace, NOT the project repo

## Resolution

Since a card in `todo` status CANNOT be blocked (`kanban_block` only works on `running`/`ready`):

1. **Comment** on the strategist's duplicate explaining it's superseded:
   ```
   kanban_comment(task_id="t_duplicate", body="SUPERSEDED — orchestrator created
       equivalent card t_correct with proper wave dependencies.")
   ```

2. **Wait** for it to promote to `ready` (when its parents complete), then block it:
   ```
   kanban_block(task_id="t_duplicate",
       reason="Superseded by t_correct (orchestrator-created).",
       kind="needs_input")
   ```

3. **Alternative:** Block the strategist's entire chain upstream (if the strategist's W1-TEST is still running, comment asking it to NOT create the downstream cards).

## Prevention

**Option A — Orchestrator re-uses strategist's cards (recommended):**
After the strategist completes FASE 0, inspect the children of the FASE 0 task. Note their IDs. Use those cards as the base for wave-by-wave dispatch. Only create new cards if the strategist's cards have wrong parents or assignments.

**Option B — Strategist does NOT create cards (alternative):**
Update the strategist FASE 0 body to say "Escribe el plan. NO crees cards Kanban — el orquestador las crea por wave."

**Option C — Idempotency on card creation:**
If the kanban system supported idempotency keys on card titles (e.g., `--idempotency-key "W2-CB-T19-T20"`), the second `kanban_create` would return the existing card ID instead of creating a duplicate. This doesn't exist yet but would be the ideal fix.
