# Orchestrator: Reviewing Blocked & Timed-Out Cards

**Date:** 2026-07-09
**Session:** Sprint 3 Wave 1 — T18 (query decomposition) + T23 (structlog)

## Pattern: Review-approve blocked cards from workers

When a worker blocks a card with `kind=needs_input` and `reason: "review-required: ..."`, the orchestrator can:

1. **Read the diffs directly** from the repo (not from the worker's workspace):
   ```bash
   git diff HEAD --stat
   git diff HEAD -- <relevant-files>
   ```

2. **Check verification evidence** left by the worker in the comment thread:
   - Test results: `tests_passed / tests_run`
   - Syntax checks
   - Any residual issues flagged

3. **Verify independently** — don't just trust the comment:
   - `git diff --stat HEAD` — confirm non-zero insertions
   - `python3 -m py_compile` on modified `.py` files
   - Key grep patterns (e.g. `print()` residual after structlog migration)

4. **If approved**, complete the card directly:
   ```python
   kanban_complete(
       summary="T18 approved: implemented hierarchical query decomposition (3 files, 32/32 tests)",
       metadata={
           "changed_files": ["models.py", "services.py", "templates.json"],
           "lines_added": 194,
           "reviewer": "orchestrator",
           "tests_passed": 32,
       },
   )
   ```
   This promotes the card to `done`, which may trigger dependent cards (e.g. W1-REVIEW) to auto-promote to `ready`.

5. **If issues found**, add a comment describing what needs changing and block the card with a clear reason instead.

## Pattern: Completing timed-out cards with partial work

When a worker times out (`timed_out` — iteration budget exhausted), the work may be materially complete. The orchestrator should decide whether the card needs a new worker run or can be closed:

### Signs the work is complete despite timeout

| Signal | What to check |
|---|---|
| Git diff is non-zero | `git diff --stat HEAD` shows insertions/deletions |
| Expected files exist | `ls <expected-files>` returns successfully |
| All modified files compile | `python3 -m py_compile` on all changed `.py` files |
| No residual problems | e.g. `grep -rn 'print(' src/ --include='*.py'` yields 0 after structlog migration |
| Tests pass | `pytest` on worker's test files |

### Action

If all checks pass, complete the card with metadata noting the timeout recovery:

```python
kanban_complete(
    summary="T23 structlog completed post-timeout. Worker migrated 71 prints across 6 files but exhausted 150-turn budget before final verification.",
    metadata={
        "changed_files": ["services.py", "synthesis_service.py", ...],
        "prints_migrated": 71,
        "prints_residual": 0,
        "py_compile": "OK (6/6 files)",
        "recovery": "orchestrator verified post-timeout",
        "timeout_cause": "worker agotó 150 iteraciones en fase de verificación — migración real ya estaba completa",
    },
)
```

## Pattern: Creating wave cards with DAG dependencies

When an orchestrator decomposes a sprint into waves and creates cards via `kanban_create`:

1. **Independent cards** (no parents) → land in `ready`, dispatcher picks them up immediately
2. **Dependent cards** (with `parents=[...]`) → land in `todo`, auto-promote to `ready` when ALL parents reach `done`
3. **Review cards** should list ALL implementation cards as parents:
   ```python
   kanban_create(
       title="W1-REVIEW: Review Wave 1",
       assignee="code-reviewer",
       parents=["t_xxx", "t_yyy"],  # both W1-CB1 and W1-CB2
       ...
   )
   ```
4. **Test cards** should list the review card as parent:
   ```python
   kanban_create(
       title="W1-TEST: Tests Wave 1",
       assignee="test-writer",
       parents=["t_zzz"],  # W1-REVIEW
       ...
   )
   ```
5. Each `kanban_create` returns `{"task_id": "t_<hex>"}` — capture these immediately to pass in `created_cards` on `kanban_complete`
