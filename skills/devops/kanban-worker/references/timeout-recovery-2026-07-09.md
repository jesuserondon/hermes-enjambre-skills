# Timeout Recovery: When "timed_out" ≠ work lost

**Date:** 2026-07-09
**Session:** W1-CB2 (T23) — Structured logging migration (71 prints → structlog)
**Task:** `t_7eefb3e6`

## What happened

The worker migrated 71 `print()` calls across 6 Python files to `structlog`, created `logging_config.py` (4KB), and added `structlog>=24.0.0` to `requirements.txt`. The actual work was **complete**. But the worker exhausted its 150-iteration budget (`Iteration budget exhausted (150/150)`) during the final verification/finalization phase — it couldn't call `kanban_complete` before the turns ran out.

The dispatcher re-queued the task as `ready` for retry.

## Recovery steps taken (orchestrator)

Instead of letting the retry re-do the migration:

1. **Checked for partial work:**
   ```bash
   git diff --stat HEAD
   # → 9 files changed, 295 insertions, 113 deletions
   ```

2. **Verified expected output files exist:**
   ```bash
   ls -la app/modules/content/logging_config.py
   # → 4124 bytes, created
   ```

3. **Checked imports across all modules:**
   ```bash
   grep -rn 'get_logger' app/modules/content/ --include='*.py'
   # → Found in services.py, writer_service.py, gap_auditor.py, 
   #   extraction_service.py, router.py
   ```

4. **Grep for residual problems:**
   ```bash
   grep -rn 'print(' app/modules/content/ --include='*.py' \
     | grep -v 'logging_config\|test_\|\.pyc'
   # → 0 residual prints
   ```

5. **Verify syntax on ALL changed files:**
   ```bash
   for f in services.py synthesis_service.py writer_service.py \
            extraction_service.py gap_auditor.py router.py; do
     python3 -m py_compile "app/modules/content/$f"
   done
   # → All 6 files OK
   ```

6. **Completed the card** with metadata showing the work was verified post-hoc.

## Key insight

The 150-iteration budget is generous but not infinite. A worker can exhaust it on tasks that require many tool calls — especially when patching across 6+ files. The worker in this case made each `print()` → `logger.info()` change as an individual `patch` call (correct approach for single-string replacements), but the sheer volume (71 replacements) consumed the budget.

**Rule of thumb:** For tasks with ≥50 individual edit operations, the worker may hit the iteration budget before final verification. Retry workers/orchestrators should check for partial work before re-executing.

## What to check on a timed_out retry

| Check | Command | Signal |
|---|---|---|
| Code changes | `git diff --stat HEAD` | Non-zero insertions/deletions |
| Output files | `ls <expected-output-path>` | File exists |
| Syntax | `python3 -m py_compile <file>` for each modified `.py` | No error |
| Residual issues | `grep -rn '<bad-pattern>' src/` | 0 matches |
| Tests | `python3 -m pytest <test-file> -v --tb=short` | Tests pass |
