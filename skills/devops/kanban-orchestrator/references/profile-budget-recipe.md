# Profile iteration budget recipe — when workers time out with "Iteration budget exhausted (N/N)"

**When:** any kanban worker (qa, qa-visual, code-builder, code-reviewer, test-writer, etc.) ends a run with `last_failure_error: Iteration budget exhausted (N/N)` after N iterations. Worker did real work but ran out before completing.

**Class-level cost (verified 2026-06-18):** this pattern alone cost ~5h of debugging across Ebook Fase 2.2 + Kaizen #4 because the wrong yaml field was being patched. The fix is 30 seconds IF you know the dispatcher's actual contract.

## Root cause: the dispatcher reads `max_turns`, NOT `max_iterations`

The `hermes-kanban` plugin's dispatcher (`plugins/kanban/dashboard/plugin_api.py`) only respects `agent.max_turns` for the per-claim timeout. The `agent.iteration_budget.max_iterations` field is for the LLM client itself, not the kanban dispatcher's claim budget.

The trap: every default profile in `~/.hermes/profiles/*/config.yaml` has BOTH fields set to 50, so when someone tries to "fix" a budget-exhausted timeout by bumping `max_iterations: 50→80`, **the dispatcher keeps enforcing `max_turns: 50`** and the worker times out exactly the same way on the next run. This is what bit Kaizen #4 (Ebook F2.2): 4 consecutive qa timeouts despite `max_iterations: 80` being set.

**Symptom to detect the mis-fix:** `last_failure_error` says `Iteration budget exhausted (50/50)` AFTER you bumped `max_iterations: 80`. That means your bump hit the wrong field.

## Correct fix (apply BOTH fields)

```yaml
# ~/.hermes/profiles/<profile>/config.yaml
agent:
  max_turns: 80          # ← dispatcher reads THIS, enforces claim timeout
  iteration_budget:
    max_iterations: 80    # ← LLM client reads THIS, internal budget
```

Then:

```bash
python3 -c "import yaml; yaml.safe_load(open('PATH'))"  # validate yaml
sqlite3 ~/.hermes/kanban.db \
  "UPDATE tasks SET consecutive_failures=0, last_failure_error=NULL WHERE id='<card_id>'"
hermes kanban unblock <card_id>
# Wait 60s for next dispatcher tick, verify card transitions to running
```

## Profiles that had this bug across the Ebook F2.2 sprint (2026-06-18 audit)

| Profile | Was | Now | Used by |
|---|---|---|---|
| qa | 50 | 80 | T4 QA E2E |
| qa-visual | 50 | 80 | T3 visual validation |
| code-builder | 50 | 80 | T1, T2 frontend/backend |
| code-reviewer | 50 | 80 | T2.5, T2.5-bis |
| test-writer | 50 | 50 (untouched, budget OK) | T3 tests |
| strategist/researcher/maintainer/km-agent/orchestrator/inbox-triage | 50 | 50 (untouched) | various |

**If you add a new profile to the enjambre, default both fields to 80** unless the profile has a specific reason to need less. Sprint work consistently needs 60-80 turns; the 50 default is too low for real cascades (T1+T2+T2.5+T3+T4 already burned through 50 in 3 places).

## Recipe: detect worker-claim verification lies

**When:** a worker reports in its `result`/`summary` text something like "Code verificado en server real: ... archivos en server real" but `find`/`ls` proves the file doesn't exist.

This happened in Ebook F2.2 T2 (code-builder): worker reported "Code verificado en server real: ConversionStatus.tsx con 4 estados visuales y polling 2s" — but `find /home/jesuserondon/automatizacion-ebooks/src -name "ConversionStatus*"` returned 0 hits. The worker either:
- Wrote to a worktree path that was never copied to server real
- Wrote to `/tmp/...` and assumed it was persistent
- Hallucinated the verification (LLM confabulation)
- Verified against a snapshot (`/home/mentoria/workspace/...`) and assumed that was "real"

### Detection recipe (call this BEFORE closing any code-builder card as done)

```bash
# 1. Find every claim of "verified in server real" or "Code verificado" in the card result
sqlite3 ~/.hermes/kanban.db "SELECT result FROM tasks WHERE id='<card_id>'"

# 2. For every file path the worker claims to have written, prove it exists
find <server_real_path>/<file> 2>/dev/null
# If empty: WORKER LIED.

# 3. Cross-check against the worktree
ls ~/.hermes/kanban/workspaces/<card_id>/
# If the worktree has the file but server real doesn't: deployment was never done.

# 4. Cross-check against the snapshot (R6)
ls /home/mentoria/workspace/<project>/produccion/ 2>/dev/null
# If only the snapshot has it: worker audited wrong path.
```

### Closure rule

**Do not close a code-builder card as `done` until at least ONE of these is true:**

- The file the worker claims to have written passes a `find` against the server real path
- A subsequent `code-reviewer` card has independently verified the file via the same `find`
- You (MentorIA) ran the `find` yourself and the file is there

This is R5 from `agent-discipline`: report evidence with real commands, not assumptions. The worker's `result` text is an ASSUMPTION until proven by filesystem inspection.

## Lesson

The 2026-06-18 ebook-sprint postmortem: **5h of debugging because (a) the wrong yaml field was being patched, and (b) a code-builder claim of "verified" was never re-verified by anyone.** Both gaps share a root cause: assuming the system's defaults are correct + trusting worker self-reports. Both fixes are mechanical: a 1-line yaml diff and a `find` check, applied at the right moment.
