# Pre-created Cards from Decomposition (DAG Clash with Orchestrator)

**Date:** 2026-07-09
**Session:** Sprint 3 FASE 0 → Wave 1 execution
**Incident:** Strategist pre-created 15 execution cards (W1-TEST through W4-QA) during decomposition. Orchestrator created fresh Wave 1 cards after approval. Duplicate W1-TEST cards dispatched simultaneously.

## The Problem

When a **strategist** profile runs FASE 0 decomposition, it may pre-create execution cards for ALL waves via `kanban_create` — including W1-TEST, W2-CB, W2-REVIEW, W2-TEST, etc. — with a complete dependency chain. When the orchestrator later creates Wave 1 cards independently, a **parallel set of cards** with different parents emerges.

Two specific failure modes:

1. **Dual W1-TEST dispatch**: Both the strategist's W1-TEST and the orchestrator's W1-TEST share the same parent (W1-REVIEW). When W1-REVIEW completes, **both** promote to `ready` and get dispatched simultaneously — duplicate work with potentially conflicting changes to the same codebase.

2. **Forked pipeline**: The strategist's downstream cards (W2-CB through W4-QA) remain in `todo` waiting on the strategist's W1-TEST. Once that completes, a second full pipeline branch becomes `ready` with tasks that duplicate the orchestrator's cards.

## Resolution Strategies

### Strategy A — Adopt pre-created cards (preferred)

After the strategist completes FASE 0, inspect the decomposition task's children:

1. `kanban_show(task_id=<decomp-task-id>)` → check `children` array
2. If non-empty, cards were pre-created. List them: `kanban_list(ids=[id1, id2, ...])`
3. **USE those cards** instead of creating new ones
4. Add comments on any pre-created cards whose body needs updating to match the approved plan
5. Do NOT create fresh copies — adopt and adjust

This keeps the DAG clean and prevents parallel branches entirely.

### Strategy B — Block duplicates post-hoc

If you already created fresh cards and then discover pre-created duplicates:

1. **For strategist cards in `todo`**: Add a comment `⚠️ SUPERSEDED — use orchestrator card <your-card-id> instead`. When they promote to `ready` (after their parent completes), block them:
   ```
   kanban_block(task_id=<strategist-card-id>, reason="superseded by <orchestrator-card-id>", kind="needs_input")
   ```

2. **For strategist cards already `running`** (e.g. a duplicate W1-TEST that got dispatched alongside yours): Let it finish. Its tests run in a separate workspace and won't conflict. Archive it when done.

### Strategy C — Create wave-by-wave (sequential)

Instead of creating all wave cards at once:

1. Create only the current wave's cards
2. After each wave completes, check the strategist's pre-created cards for matching tasks
3. Adopt them (update body/parents as needed) instead of creating fresh ones
4. This prevents fork entirely but requires more orchestrator turns across waves

## Detection Checklist

```python
# After strategist decomposition completes:
result = kanban_show(task_id=<decomp-task-id>)
if result.get("children"):
    print(f"⚠️ {len(result['children'])} pre-created cards detected!")
    for child_id in result["children"]:
        child = kanban_show(task_id=child_id)
        print(f"  {child_id}: {child['title']} → {child['assignee']}")
    print("Apply Strategy A: adopt pre-created cards, do not create fresh ones.")
```

## Root Cause

The strategist's task body in FASE 0 decomposition says "create the plan AND create Kanban cards". The orchestrator's independent card creation later creates the clash. The decomposition spec should either:
- Explicitly tell the strategist NOT to create execution cards (only write the plan file)
- Or tell the orchestrator to use the pre-created cards

**Recommendation:** Decomposition tasks should write the plan file only. Execution cards should be created by the orchestrator wave-by-wave, with knowledge of any pre-created cards.
