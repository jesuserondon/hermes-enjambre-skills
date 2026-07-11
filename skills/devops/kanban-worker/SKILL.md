---
name: kanban-worker
description: Pitfalls, examples, and edge cases for Hermes Kanban workers. The lifecycle itself is auto-injected into every worker's system prompt as KANBAN_GUIDANCE (from agent/prompt_builder.py); this skill is what you load when you want deeper detail on specific scenarios.
tags: [kanban, multi-agent, collab, workflow, pitfalls]
related_skills: [kanban-orchestrator, meta-orquestador-v2]
version: 2.4.1
platforms: [linux, macos, windows]
environments: [kanban]
updated: 2026-07-09
updates: |
  v2.4.2 (2026-07-09): Added references/vcr-e2e-testing-2026-07-09.md
    (VCR cassette recording pattern for API-dependent E2E tests) and
    references/handler-infrastructure-fixes-2026-07-09.md (3 CRIT fixes
    to handlers: hermes send syntax, cron registration, HERMES_HOME path
    in event-bus). Added "Wave cardinality: co-locating related features"
    pattern section. See Sprint 3 Portal IA (W3-CB T21+T22+T24).
  v2.4.1 (2026-07-09): Added Pitfall: "False-done detection" — code-builder
    can transition cards to done without writing code. Detection checklist
    (git diff, grep, stat) and orchestrator recovery (correction card, not
    re-dispatch). See Sprint 3 Portal IA session (W2-CB T19+T20).
  v2.4.0 (2026-07-09): Extended "Retry scenarios" — timed_out no longer
    assumes work was lost. Added verification checklist (git diff, py_compile,
    grep residuals) to check for materially-complete work before re-doing.
    See session: W1-CB2 T23 structlog timed out at 150 turns but 71 prints
    were already migrated, 0 residual, 6 files compiled OK.
  v2.3.0 (2026-06-23): Post-refactor architecture update. Added "Handlers
    idempotentes y patrón script-backed" section documenting the 4 handlers
    that replace reactive cron-based monitoring (on_sprint_closed,
    on_card_stuck, on_dispatcher_idle, on_memory_pressure). Added cross-
    reference to meta-orquestador-v2 (canonical procedure source). Added
    SOUL P-16/P-17/P-18 references (sprint-closed, reactividad-cero,
    check-in-usuario). Added script-backed pattern guidance.
  v2.2.0 (2026-06-23): Added pitfall #5 — "Kanban DB has TWO empty decoy
    paths and ONE live one". The three kanban DB locations
    (~/.hermes/kanban.db live, ~/.hermes/kanban/kanban.db empty,
    ~/.hermes/profiles/default/kanban.db missing) cost the "Estatus?"
    turn 3+ tool calls to triangulate. Documented canonical tasks schema
    (no `updated_at` column — use created_at/completed_at) and 6 worked
    status-query patterns. See references/kanban-db-schema-2026-06-23.md
    for full schema dump + the 3-decoy-paths discovery recipe.
  v2.1.0 (2026-06-20): Added "CLI pitfalls" section documenting the 4 hard
    lessons from sprint A1 of the Ebook audit: (1) kanban-create-safe not on
    PATH, (2) wrapper does not support --parent/--idempotency-key/
    --max-runtime/--initial-status, (3) --priority is int not string,
    (4) task_links schema is (parent_id, child_id) not (parent_task_id,
    child_task_id). Also added "E2E pipeline smoke test" recipe — run a dummy
    card before launching a real sprint to catch dead dispatcher, missing
    preflight, or broken skills in 90s instead of 30min.
  v2.0.0: original
metadata:
  hermes:
    tags: [kanban, multi-agent, collab, workflow, pitfalls]
    related_skills: [kanban-orchestrator, meta-orquestador-v2]
---

# Kanban Worker — Pitfalls and Examples

> You're seeing this skill because the Hermes Kanban dispatcher spawned you as a worker with `--skills kanban-worker` — it's loaded automatically for every dispatched worker. The **lifecycle** (6 steps: orient → work → heartbeat → block/complete) also lives in the `KANBAN_GUIDANCE` block that's auto-injected into your system prompt. This skill is the deeper detail: good handoff shapes, retry diagnostics, edge cases.

> **Canonical procedure (post-2026-06-23):** For the full enjambre operating manual — skill loading order, pre-action diagnostics, handler interaction, circuit breakers — see `meta-orquestador-v2` (`~/.hermes/skills/devops/meta-orquestador-v2/SKILL.md`). That skill is the single source of truth for procedure post-refactor. This skill covers worker-specific pitfalls and edge cases; it does NOT duplicate the canonical procedure.

## Workspace handling

Your workspace kind determines how you should behave inside `$HERMES_KANBAN_WORKSPACE`:

| Kind | What it is | How to work |
|---|---|---|
| `scratch` | Fresh tmp dir, yours alone | Read/write freely; it gets GC'd when the task is archived. |
| `dir:<path>` | Shared persistent directory | Other runs will read what you write. Treat it like long-lived state. Path is guaranteed absolute (the kernel rejects relative paths). |
| `worktree` | Git worktree at the resolved path | If `.git` doesn't exist, run `git worktree add <path> ${HERMES_KANBAN_BRANCH:-wt/$HERMES_KANBAN_TASK}` from the main repo first, then cd and work normally. Commit work here. |

## Tenant isolation

If `$HERMES_TENANT` is set, the task belongs to a tenant namespace. When reading or writing persistent memory, prefix memory entries with the tenant so context doesn't leak across tenants:

- Good: `business-a: Acme is our biggest customer`
- Bad (leaks): `Acme is our biggest customer`

## Good summary + metadata shapes

The `kanban_complete(summary=..., metadata=...)` handoff is how downstream workers read what you did. Patterns that work:

**Coding task:**
```python
kanban_complete(
    summary="shipped rate limiter — token bucket, keys on user_id with IP fallback, 14 tests pass",
    metadata={
        "changed_files": ["rate_limiter.py", "tests/test_rate_limiter.py"],
        "tests_run": 14,
        "tests_passed": 14,
        "decisions": ["user_id primary, IP fallback for unauthenticated requests"],
    },
)
```

**Coding task that needs human review (review-required):**

For most code-changing tasks, the work isn't truly *done* until a human reviewer has eyes on it. Block instead of complete, with `reason` prefixed `review-required: ` so the dashboard surfaces the row as needing review. Drop the structured metadata (changed files, test counts, diff/PR url) into a comment first, since `kanban_block` only carries the human-readable reason — comments are the durable annotation channel. Reviewer either approves and runs `hermes kanban unblock <id>` (which re-spawns you with the comment thread for any follow-ups) or asks for changes via another comment.

```python
import json

kanban_comment(
    body="review-required handoff:\n" + json.dumps({
        "changed_files": ["rate_limiter.py", "tests/test_rate_limiter.py"],
        "tests_run": 14,
        "tests_passed": 14,
        "diff_path": "/path/to/worktree",  # or PR url if pushed
        "decisions": ["user_id primary, IP fallback for unauthenticated requests"],
    }, indent=2),
)
kanban_block(
    reason="review-required: rate limiter shipped, 14/14 tests pass — needs eyes on the user_id/IP fallback choice before merging",
)
```

Use `kanban_complete` only when the task is genuinely terminal — e.g. a one-line typo fix, a docs change with no functional consequences, or a research task where the artifact IS the writeup itself.

**Research task:**
```python
kanban_complete(
    summary="3 competing libraries reviewed; vLLM wins on throughput, SGLang on latency, Tensorrt-LLM on memory efficiency",
    metadata={
        "sources_read": 12,
        "recommendation": "vLLM",
        "benchmarks": {"vllm": 1.0, "sglang": 0.87, "tensorrt": 0.72},
    },
)
```

**Review task:**
```python
kanban_complete(
    summary="reviewed PR #123; 2 blocking issues found (SQL injection in /search, missing CSRF on /settings)",
    metadata={
        "pr_number": 123,
        "findings": [
            {"severity": "critical", "file": "api/search.py", "line": 42, "issue": "raw SQL concat"},
            {"severity": "high", "file": "api/settings.py", "issue": "missing CSRF middleware"},
        ],
        "approved": False,
    },
)
```

Shape `metadata` so downstream parsers (reviewers, aggregators, schedulers) can use it without re-reading your prose.

## Claiming cards you actually created

If your run produced new kanban tasks (via `kanban_create`), pass the ids in `created_cards` on `kanban_complete`. The kernel verifies each id exists and was created by your profile; any phantom id blocks the completion with an error listing what went wrong, and the rejected attempt is permanently recorded on the task's event log. **Only list ids you captured from a successful `kanban_create` return value — never invent ids from prose, never paste ids from earlier runs, never claim cards another worker created.**

```python
# GOOD — capture return values, then claim them.
c1 = kanban_create(title="remediate SQL injection", assignee="security-worker")
c2 = kanban_create(title="fix CSRF middleware", assignee="web-worker")

kanban_complete(
    summary="Review done; spawned remediations for both findings.",
    metadata={"pr_number": 123, "approved": False},
    created_cards=[c1["task_id"], c2["task_id"]],
)
```

```python
# BAD — claiming ids you don't have captured return values for.
kanban_complete(
    summary="Created remediation cards t_a1b2c3d4, t_deadbeef",  # hallucinated
    created_cards=["t_a1b2c3d4", "t_deadbeef"],                   # → gate rejects
)
```

If a `kanban_create` call fails (exception, tool_error), the card was NOT created — do not include a phantom id for it. Retry the create, or omit the id and mention the failure in your summary. The prose-scan pass also catches `t_<hex>` references in your free-form summary that don't resolve; these don't block the completion but show up as advisory warnings on the task in the dashboard.

## Block reasons that get answered fast

Bad: `"stuck"` — the human has no context.

Good: one sentence naming the specific decision you need. Leave longer context as a comment instead.

```python
kanban_comment(
    task_id=os.environ["HERMES_KANBAN_TASK"],
    body="Full context: I have user IPs from Cloudflare headers but some users are behind NATs with thousands of peers. Keying on IP alone causes false positives.",
)
kanban_block(reason="Rate limit key choice: IP (simple, NAT-unsafe) or user_id (requires auth, skips anonymous endpoints)?")
```

The block message is what appears on the dashboard / gateway notifier. The comment is the deeper context a human reads when they open the task.

## Heartbeats worth sending

Good heartbeats name progress: `"epoch 12/50, loss 0.31"`, `"scanned 1.2M/2.4M rows"`, `"uploaded 47/120 videos"`.

Bad heartbeats: `"still working"`, empty notes, sub-second intervals. Every few minutes max; skip entirely for tasks under ~2 minutes.

## Retry scenarios

If you open the task and `kanban_show` returns `runs: [...]` with one or more closed runs, you're a retry. The prior runs' `outcome` / `summary` / `error` tell you what didn't work. Don't repeat that path. Typical retry diagnostics:

- `outcome: "timed_out"` — the previous attempt hit `max_runtime_seconds` OR exhausted its iteration budget (turns). **Do not assume the work is lost.** The worker may have finished the actual changes but run out of turns during final verification/cleanup. Before re-doing work:
  - Check `git diff --stat` in the workspace for non-zero changes
  - Check that expected output files exist (e.g. new module files, modified templates)
  - Verify syntax: `python3 -m py_compile` on modified `.py` files
  - Grep for residual problems (e.g. leftover `print()` after a structlog migration)
  - If the work is materially complete, verify + complete instead of re-doing it
  - If no partial work exists, then chunk the task or reduce scope on retry
- `outcome: "crashed"` — OOM or segfault. Reduce memory footprint.
- `outcome: "spawn_failed"` + `error: "..."` — usually a profile config issue (missing credential, bad PATH). Ask the human via `kanban_block` instead of retrying blindly.
- `outcome: "reclaimed"` + `summary: "task archived..."` — operator archived the task out from under the previous run; you probably shouldn't be running at all, check status carefully.
- `outcome: "blocked"` — a previous attempt blocked; the unblock comment should be in the thread by now.

## Handlers idempotentes y patrón script-backed (post-refactor 2026-06-23)

The enjambre was refactored on 2026-06-23. Three structural changes affect how workers operate:

1. **4 handlers idempotentes** now listen to `task_events` (written automatically by the dispatcher on every status change). They replace the old reactive pattern of "add a cron for each failure". Workers do NOT invoke handlers directly — handlers fire automatically. But workers should know they exist:

| Handler | Path | Trigger | What it does |
|---|---|---|---|
| `on_sprint_closed.py` | `~/.hermes/handlers/on_sprint_closed.py` | Sprint X.Y closed (≥2 cards done) | Notifies with summary, suggests updating `active_plan.json`. Dedup by sprint_id. |
| `on_card_stuck.py` | `~/.hermes/handlers/on_card_stuck.py` | Card blocked >15min with cf≥1 | Applies R-2 auto-recovery if code verified on disk; escalates if not. |
| `on_dispatcher_idle.py` | `~/.hermes/handlers/on_dispatcher_idle.py` | Dispatcher idle >2h with stuck cards | Proactive check-in to user, circuit breaker 1/24h. |
| `on_memory_pressure.py` | `~/.hermes/handlers/on_memory_pressure.py` | MEMORY.md >85% | Suggests archiving (requires Nivel 2 OK). |

2. **Script-backed pattern is mandatory** (SOUL P-17 — Reactividad-Cero). When a cron or monitoring task needs to decide whether to notify, the **script** decides (exit 0 = notify, exit 1 = silent), and the LLM agent only redacts the message. This eliminates the antipattern where a truncated LLM cron delivers broken responses. If you're writing a monitoring script, follow this pattern — do NOT let the LLM decide whether to fire.

3. **SOUL rules P-16/P-17/P-18** are immutable and govern the post-refactor system:
   - **P-16 (Sprint-Cerrado)**: On `sprint.closed` event, certify against `~/.hermes/state/active_plan.json` before accepting the next sprint. Drift >24h → escalate to user (Nivel 2).
   - **P-17 (Reactividad-Cero)**: PROHIBITED to add a cron job for something that has a Kanban event equivalent. If a `task_events` signal exists → use a handler, not a cron.
   - **P-18 (Check-in-Usuario)**: If dispatcher detects 0 kanban.db changes for >2h AND there are stuck cards → notify user once per 24h (circuit breaker via `/tmp/handler-dispatcher-idle-notified`). No more "7h silent" incidents.

For the full canonical procedure (skill loading order, pre-action diagnostics, handler interaction flows, rollback, circuit breakers), load `meta-orquestador-v2`. For the umbrella operational system (auto-recovery scripts, state files), load `enjambre-autogestion`.

## Notification routing

You can configure the gateway to receive cross-profile Kanban task notifications by adding `notification_sources` to `~/.hermes/config.yaml`.
- `notification_sources: ['*']` accepts subscriptions from all profiles.
- `notification_sources: ['default', 'zilor-ppt']` or `"default,zilor-ppt"` restricts subscriptions to specified profiles.
- Omitting the key keeps the default behavior (profile isolation).

## Do NOT

- Call `delegate_task` as a substitute for `kanban_create`. `delegate_task` is for short reasoning subtasks inside YOUR run; `kanban_create` is for cross-agent handoffs that outlive one API loop.
- Call `clarify` to ask the human a question. You are running headless — there is no live user to answer. The call will time out (default ~120s) and the task will sit silently in `running` with no signal that it needs input. Use `kanban_comment` (context) + `kanban_block(reason=...)` (decision needed) instead — the task surfaces on the board as blocked, the operator sees it, unblocks with their answer in a comment, and you respawn with the thread.
- Modify files outside `$HERMES_KANBAN_WORKSPACE` unless the task body says to.
- Create follow-up tasks assigned to yourself — assign to the right specialist.
- Complete a task you didn't actually finish. Block it instead.

## Pitfalls

**False-done detection: code-builder marks done without writing code (Sprint 3 Portal IA, 2026-07-09).**
During Sprint 3, W2-CB (code-builder, T19+T20) transitioned to `done` but code-reviewer found **0 changes in git working tree** — 5 of 6 functional requirements absent. The worker reported completion without implementing anything.

This is a variation of R34 (código fantasma in `agent-discipline`): R34 covers code *written but not committed*; this covers code *never written at all*.

**Detection checklist for code-reviewer (or orchestrator) when a code-builder card claims `done`:**

```bash
# 1. Check git for real changes
cd /home/jesuserondon/automation/ia-portal/
git log --oneline -5 --format='%h %s %ci'     # recent commits from this worker?
git diff HEAD --stat                           # uncommitted changes?

# 2. Grep the claimed changes (use task title for search terms)
grep -rn "MAX_ITERATIONS\|threshold\|T19\|T20" modules/content/

# 3. Check file modification times
stat -c '%n %y' modules/content/*.py | tail -5

# 4. If 0 changes in git AND 0 evidence in grep → false-done
#    → Block card with "needs-changes" + list of missing requirements
```

**Orchestrator recovery:** If code-reviewer blocks with `needs-changes`, do NOT re-dispatch the same card. Create a **fresh correction card** for code-builder with the specific missing requirements listed. The old card stays `blocked` as evidence track. Only after the correction card is `done` AND re-reviewed, unblock the original REVIEW card.

**Prevention (orchestrator, card body pattern):** When creating code-builder cards with code-reviewer dependency, include: *"Before marking done, verify with `git diff HEAD --stat` that changes are real and `git log --oneline -3` shows your commits."*

**Task state can change between dispatch and your startup.** Between when the dispatcher claimed and when your process actually booted, the task may have been blocked, reassigned, or archived. Always `kanban_show` first. If it reports `blocked` or `archived`, stop — you shouldn't be running.

**Workspace may have stale artifacts.** Especially `dir:` and `worktree` workspaces can have files from previous runs. Read the comment thread — it usually explains why you're running again and what state the workspace is in.

**Don't rely on the CLI when the guidance is available.** The `kanban_*` tools work across all terminal backends (Docker, Modal, SSH). `hermes kanban <verb>` from your terminal tool will fail in containerized backends because the CLI isn't installed there. When in doubt, use the tool.

## CLI fallback (for scripting)

Every tool has a CLI equivalent for human operators and scripts:
- `kanban_show` ↔ `hermes kanban show <id> --json`
- `kanban_complete` ↔ `hermes kanban complete <id> --summary "..." --metadata '{...}'`
- `kanban_block` ↔ `hermes kanban block <id> "reason"`
- `kanban_create` ↔ `hermes kanban create "title" --assignee <profile> [--parent <id>]`
- etc.

Use the tools from inside an agent; the CLI exists for the human at the terminal.

## Bulk-patch technique: `execute_code` for across-file changes (lesson 2026-07-09)

When the same change needs to be applied across multiple files (e.g. adding `timeout=10` + `PRAGMA journal_mode=WAL` to 9 SQLite connections across 5 files), **do NOT use individual `patch` calls.** The `patch` tool frequently fails on:

- Escape-drift (quotes getting backslash-escaped by the tool serialization layer)
- Context-matching issues when multiple occurrences have slightly different whitespace
- Repeated fails trigger the "same_tool_failure_warning" loop (3+ fails blocks further attempts)

Use `execute_code` with Python regex instead — it handles ALL files in one shot:

```python
import re
from pathlib import Path

FILES = ["enjambre-event-bus.py", "on_card_stuck.py", ...]
STAGE = Path("/home/mentoria/workspace/Estudio MOA/staging")

for fname in FILES:
    path = STAGE / fname
    text = path.read_text()
    lines = text.split('\n')
    changes = 0
    for i, line in enumerate(lines):
        if 'sqlite3.connect(' in line and 'timeout=' not in line:
            # Apply transformation here — regex, string replace, etc.
            lines[i] = line.replace('sqlite3.connect(', 'sqlite3.connect(', 1)
            # Add timeout, PRAGMA, etc.
            changes += 1
    path.write_text('\n'.join(lines))
    print(f"{fname}: {changes} changes")
```

**Also batch-smoke-test and batch-deploy** in the same script to avoid 3+ terminal calls per file.

This pattern is mandatory when: touching the same code pattern (connect call, import, flag) in N≥3 files. For single-file changes, individual `patch` calls are fine. For multi-file bulk patterns, Python beats patch every time.

These cost a few minutes each the first time. Save the next session the trip.

## Wave cardinality: co-locating related features in one card

When decomposing a wave/phase, features that touch **the same files** can live in one card to reduce review cycles. Features that touch **disjoint files** should be parallel cards.

**Pattern verified in Sprint 3 Portal IA (W3-CB):** T21 (quality scoring), T22 (citation verification), and T24 (health endpoint) were combined into ONE code-builder card even though they're 3 distinct features. Why this worked:

| Feature | Files touched | Overlap |
|---|---|---|
| T21 Quality scoring | `services.py`, `synthesis_service.py`, `models.py` | ✅ All touch synthesis flow |
| T22 Citation verifier | `citation_verifier.py` (new), `services.py` | ✅ Touches services.py |
| T24 Health endpoint | `router.py`, `health_service.py` (new) | ✅ Router — minimal overlap |

**Decision rule for combining vs splitting:**

```python
def should_combine(features: list) -> bool:
    """Return True if features belong in one card."""
    files_by_feature = [set(f["files"]) for f in features]
    shared = set.intersection(*files_by_feature) if files_by_feature else set()
    disjoint = len(set.union(*files_by_feature)) if files_by_feature else 0
    
    # Combine if: share ≥1 file OR total files ≤ 6 (one worker's budget)
    # Split if: 0 shared files AND >6 total files
    return bool(shared) or disjoint <= 6
```

**When to SPLIT (parallel cards, adjacent waves):**
- Features touch **completely disjoint** file sets (e.g., T18 only `models.py` + `services.py`, T23 only `logging_config.py` + all other files)
- One feature requires extensive testing that would delay the other
- One feature carries external risk (API calls, credits cost) — isolate it

**When to COMBINE (single card):**
- Features share ≥1 critical file (merge conflicts if done in parallel)
- Features are small-medium (<300 LOC total, <6 files total)
- Features share a test file scope (test same module)

**Cost-benefit from Sprint 3:**
- W3-CB combined (3 features) → 1 CB card → 1 REVIEW → 1 TEST = 3 cards, ~2h
- Would have been 3 CB → 3 REVIEW → 3 TEST = 9 cards, ~5h+ if split
- **Savings:** 6 fewer cards, ~3h less orchestration overhead

**Anti-pattern:** Combining features that touch the SAME critical file in ways that conflict (both adding code at the same line number range). Mitigation: if two features both append methods to `services.py`, they can coexist; if both modify `should_stop()` in `gap_auditor.py`, they conflict — either combine into one card or sequence them.

**1. `kanban-create-safe` is NOT on PATH by default.** The wrapper lives at `~/.hermes/bin/kanban-create-safe` and `~/.hermes/bin/` is not on the default `PATH`. Invoking it as a bare command yields `command not found` and NO card is created (silent failure — you lose 5+ minutes debugging). Always invoke with the absolute path:
```bash
~/.hermes/bin/kanban-create-safe --assignee <profile> --skills agent-discipline,kanban-worker --title "..." --body "..."
```
To put it on PATH for the current shell: `export PATH="$HOME/.hermes/bin:$PATH"`. For permanent, add to `~/.bashrc`. Do NOT trust a fresh bash session to inherit it.

**2. `kanban-create-safe` does NOT support `--parent`, `--idempotency-key`, `--max-runtime`, `--initial-status`, or `--workspace`.** It only forwards `--title`, `--assignee`, `--skill` (repeats for each), `--body`, `--priority`. For cards with parents or runtime caps, drop down to the underlying CLI with a manual preflight first:
```bash
# 1) Preflight manually (R29):
python3 ~/.hermes/scripts/kanban-preflight.py --assignee <profile> --skills agent-discipline,kanban-worker --strict || exit 1
# 2) Then create with parent + runtime + idempotency:
hermes kanban create "title" --assignee <profile> --skill agent-discipline --skill kanban-worker --parent t_xxx --parent t_yyy --max-runtime 5m --idempotency-key "audit-A1-2026-06-20"
```
A card with `--parent` lands in status `todo` (DAG-respected: dispatcher will not start it until all parents complete), NOT in `ready`. That is intended behavior — verify the status before assuming the card is enqueued.

**3. `--priority` is an int, not a string.** `--priority high` fails with `error: argument --priority: invalid int value: 'high'`. Either omit it (priority 0 default) or pass a number. Convention: `--priority 10` for "above average", `--priority 100` for "drop everything".

**4. `task_links` schema is `(parent_id, child_id)`, NOT `(parent_task_id, child_id)`.** Diagnostic queries that assume `parent_task_id` fail with `no such column`. Correct query:
```bash
sqlite3 ~/.hermes/kanban.db "SELECT child_id, parent_id FROM task_links WHERE child_id IN ('t_xxx','t_yyy') OR parent_id IN ('t_xxx','t_yyy') ORDER BY child_id;"
```

**5. Kanban DB has TWO empty decoy paths and ONE live one (status query gotcha, 2026-06-23).** Three locations exist for the kanban SQLite DB; only one has data:
| Path | Status | Why it exists |
|---|---|---|
| `~/.hermes/kanban.db` | **LIVE (3.2 MB, 402 tasks)** | The real database — read this one. |
| `~/.hermes/kanban/kanban.db` | empty (0 bytes) | Legacy / abandoned symlink target. |
| `~/.hermes/profiles/default/kanban.db` | does not exist | Assumed from profile layout — wrong. |

**Always start with** `.schema tasks` if the query errors with "no such table" or "no such column":
```bash
sqlite3 ~/.hermes/kanban.db ".schema tasks" | head -20
```

**Canonical columns** on `tasks` (verified 2026-06-23, useful for status / health queries):
- `id` (TEXT PRIMARY KEY, `t_<hex>`)
- `title` (TEXT)
- `status` (TEXT: `done|cancelled|archived|running|blocked|ready|review-required|queued`)
- `assignee` (TEXT)
- `priority` (INTEGER, 0 default)
- `created_at`, `started_at`, `completed_at` (INTEGER, unix seconds) — **NO `updated_at` column**
- `consecutive_failures` (INTEGER, default 0) — for circuit breaker
- `worker_pid`, `claim_lock`, `claim_expires` (dispatcher state)

**Quick "is the enjambre idle?" query:**
```bash
sqlite3 ~/.hermes/kanban.db "SELECT status, COUNT(*) FROM tasks GROUP BY status;"
# If you only see `done` and `archived`, the enjambre is idle.
```

**Quick "what's stuck?" query:**
```bash
sqlite3 ~/.hermes/kanban.db "SELECT id, assignee, status, consecutive_failures, worker_pid FROM tasks WHERE status IN ('running','blocked','ready','review-required') AND (worker_pid IS NOT NULL OR consecutive_failures > 0) ORDER BY consecutive_failures DESC LIMIT 10;"
```

**Pitfall for status queries on this DB:** the date column you want is `created_at` (or `completed_at`), not `updated_at`. If a query needs "recent activity", `ORDER BY created_at DESC` works; `ORDER BY updated_at` returns `Error: in prepare, no such column: updated_at`.

See `references/kanban-db-schema-2026-06-23.md` for the full schema dump + worked status-query examples.

## E2E pipeline smoke test (before launching a real sprint)

Before creating a real sprint (e.g. A1, B2, F3.4), validate the full pipeline end-to-end with a dummy card. Cost: 90 seconds. Catches: dead dispatcher, missing preflight, broken skills, broken wrapper.

```bash
# Create dummy
hermes kanban create "TEST_E2E_VALIDATION_PIPELINE_<tag>" \
  --assignee qa --skill agent-discipline --skill kanban-worker \
  --body "Test E2E. If you read this, run 'hermes kanban complete' with summary='E2E OK' and metadata={test:passed}. DO NOT implement anything." \
  --idempotency-key "e2e-test-<tag>-<date>" --max-runtime 5m

# Wait 75-90s for dispatcher to pick it up
sleep 75

# Verify it auto-completed
sqlite3 ~/.hermes/kanban.db "SELECT id, status, assignee, completed_at IS NOT NULL as done FROM tasks WHERE title='TEST_E2E_VALIDATION_PIPELINE_<tag>';"
# Expected: status=done, done=1

# Archive it so it doesn't pollute the board
hermes kanban archive <id>
```

If the dummy stays in `ready` after 90s, the dispatcher is broken (check `systemctl --user is-active hermes-gateway` and `~/.hermes/state/gateway.log`). If it transitions to `running` and dies, the skills are invalid for that profile (run `kanban-preflight.py --assignee <profile> --skills ... --strict`).
