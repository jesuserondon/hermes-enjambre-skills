# playwright-ui-qa — Dispatcher Bug (2026-06-18)

## Symptom

When `playwright-ui-qa` is passed via `--skill` to any `hermes kanban create` command, the dispatcher rejects it with:

```
Error: Unknown skill(s): playwright-ui-qa
```

Verified via `hermes kanban log <card_id>` — the error appears verbatim in the dispatcher's stderr.

## Why it happens (verified, 2026-06-18)

The skill file EXISTS in BOTH locations:

```bash
$ ls /home/mentoria/.hermes/skills/devops/playwright-ui-qa/SKILL.md
/home/mentoria/.hermes/skills/devops/playwright-ui-qa/SKILL.md

$ ls /home/mentoria/.hermes/profiles/orchestrator/skills/devops/playwright-ui-qa/SKILL.md
/home/mentoria/.hermes/profiles/orchestrator/skills/devops/playwright-ui-qa/SKILL.md
```

Both paths exist. The dispatcher still rejects the skill. The bug is in the dispatcher's name validation (likely a hyphen-name handling bug, OR duplicate-load detection), not in the filesystem.

## Cascade effect

When the dispatcher rejects `playwright-ui-qa`, the worker process spawns, fails skill validation, and dies silently in <60 seconds:

- `pid X not alive` in `last_failure_error`
- `consecutive_failures >= 2` after 2 ticks
- `last_heartbeat_at` stays NULL
- No task_runs entry created (the LLM never ran)

Verified pattern: Sprint F3.3 master card `t_17686e1d` crashed 3 times in 3 dispatch ticks (runs #417, #418, then circuit-broken) before I gave up and created `t_42bdb9bf` without the skill flag.

## Workaround (verified to work, 2026-06-18)

**Never pass `playwright-ui-qa` in `--skill`.**

The 11 worker profiles that may need Playwright validation already have the skill in their own config and load it automatically when the dispatcher spawns them:

- `qa-visual` (the primary user)
- `code-builder`
- `code-reviewer`
- `test-writer`
- `qa`
- `researcher`
- `strategist`
- `ops-watch`
- `workspace`
- `inbox-triage`
- `km-agent`
- `maintainer`

Verified via:
```bash
for p in qa-visual code-builder code-reviewer test-writer qa researcher strategist ops-watch workspace inbox-triage km-agent maintainer; do
  ls /home/mentoria/.hermes/profiles/$p/skills/devops/playwright-ui-qa 2>/dev/null && echo "✓ $p"
done
```

When you create a T4' visual card with `--assignee qa-visual`, the profile's own skill resolution loads `playwright-ui-qa` automatically. No `--skill` flag needed.

## Safe `--skill` set for orchestrator cards (verified 2026-06-18)

```bash
hermes kanban create \
  --assignee orchestrator \
  --skill kanban-orchestrator \
  --skill multi-phase-orchestrator \
  --skill agent-discipline \
  --skill kanban-worker \
  ...
```

These 4 skills:
1. Exist in every profile's skills dir (verified 2026-06-18)
2. Are accepted by the dispatcher (verified)
3. Provide the full orchestrator + discipline + lifecycle surface

`kanban-worker` is auto-injectable but can also be explicitly passed without triggering the `playwright-ui-qa` bug. Verified.

## Recovery recipe (when card is already crashed)

```bash
# 1. Verify crash signature
sqlite3 /home/mentoria/.hermes/kanban.db \
  "SELECT id, status, consecutive_failures, substr(last_failure_error,1,200)
   FROM tasks WHERE id='<card_id>'"

# Should show: status=blocked, consecutive_failures=2+, err="pid X not alive"

# 2. Create a NEW card without --skill playwright-ui-qa (NOT retry the same)
hermes kanban create \
  --assignee orchestrator \
  --body "<same body>" \
  "<same title>"

# 3. Dispatch
hermes kanban dispatch --max 1

# 4. Archive the crashed card
hermes kanban archive <crashed_card_id> \
  "R-11 recovery: orchestrator crashed due to --skill playwright-ui-qa dispatcher bug. New card <new_id> created without the offending flag."
```

## Why I document this separately

The general skill resolution bug (skills not in profile's skills dir) is already documented in SKILL.md ("Skill name resolution" pitfall, line ~625). This reference is the SPECIFIC case where the skill DOES exist in the profile but the dispatcher still rejects it. Different failure mode, different workaround.