# Kanban Task Lookup Quirks — verifying task existence

When the user names a task by id (`t_abc12345`) and you need to do *anything* to it (reclaim, unblock, complete, show, tail, dispatch), verify it actually exists first. The pitfalls in `SKILL.md` cover "the task exists but is in a tricky state" — this reference covers the **task may not exist at all** case, which is more common than you'd think.

## Why this matters

8 hex characters is ~4.3 billion options. Users misremember ids constantly, copy old ids from prior sessions, or conflate a mental note ("I had a card about X") with a card they actually created. If you trust the id and act on it, the failure modes are:

- **Spurious `hermes kanban show` `no such task` exit_code=0 with no trace** — looks like success, hides the miss from your audit trail.
- **Spawning a duplicate card** because you assumed "the id was right, it must just be archived or hidden" — now the board has two cards with similar titles and the audit trail lies.
- **Hallucinating task metadata** — inventing a title/assignee to fill in the gap and dispatching work against the wrong brief.

## The 4-step existence check (in order of cost)

```bash
# 1. CLI show — cleanest, returns "no such task: <id>" for non-existent
hermes kanban show t_abc12345

# 2. Raw DB check — surfaces archived/terminal-state tasks more reliably
sqlite3 ~/.hermes/kanban.db "SELECT id, title, status, assignee, datetime(completed_at,'unixepoch') FROM tasks WHERE id='t_abc12345'"

# 3. Worktree check — task existed but was never dispatched
ls /home/mentoria/.hermes/kanban/workspaces/t_abc12345/ 2>&1

# 4. Worker log check — task was dispatched but no worker ever claimed it
ls /home/mentoria/.hermes/kanban/logs/t_abc12345.log 2>&1
```

If all 4 return empty/missing, the task **never existed** in this kanban. Surface to the user:

```
🔍 La card t_abc12345 no existe en el kanban
- show: "no such task"
- sqlite: 0 rows
- workspace: missing
- log: missing
🎯 ¿La creo nueva con título X, o buscas la real por descripción/asignee?
```

## The `kanban list` filter caveat

`hermes kanban list` prints everything in the board but with a paginated/limited output (the first ~30 visible). If you're looking for a card by partial title, **don't** eyeball the listing and conclude "it doesn't exist" — use a SQL filter against the DB:

```bash
sqlite3 ~/.hermes/kanban.db "SELECT id, status, assignee FROM tasks WHERE title LIKE '%index.html%' OR body LIKE '%qa-visual%' ORDER BY created_at DESC LIMIT 20"
```

This caught the 2026-06-15 phantom case: the user remembered "the card with that id was about qa-visual validating index.html" but didn't know the real id. SQL filter by description + assignee surfaced 8 candidates, none of which was `t_3b97e1c3` — confirming the id was wrong before doing anything else.

## When to skip the existence check

- **Just-created card in the same session.** If you ran `hermes kanban create` and got a task id back 30 seconds ago, you can act on it directly. The CLI confirms creation with the id; trust that until you see a "no such task" error.
- **Card id came from a `hermes kanban list` / `show` output you read minutes ago.** The DB hasn't been touched by other actors in the meantime.
- **Workflow automation that the dispatcher owns** (parent promotion, child auto-promotion on parent-done) — those use parent links the dispatcher manages, not user-supplied ids.

## What to do when the user gives a wrong id and you can't find the real one

1. Don't guess. Don't create a card with a guessed title.
2. Ask the user with a tight scope: "no existe `t_3b97e1c3` en el board. ¿La creo nueva, o tienes el título/asignee para buscar la real?"
3. If they have partial info (assignee, description, time window), run the SQL filter and show the top 3-5 candidates with their ids. Let the user pick.
4. If they don't have more info, propose creating a new card with a clear title that includes the date and the user's exact words, so the audit trail shows "this is a new card, not a recovery of a lost one."

## Verified incident: 2026-06-15 phantom `t_3b97e1c3`

User asked to dispatch a Codex QA-visual card with id `t_3b97e1c3` to validate an `index.html`. The id didn't exist in any of the 4 checks. Running the SQL filter by description (`%index.html%`, `%qa-visual%`) surfaced 8 candidates with the qa-visual assignee, but `t_3b97e1c3` was not among them. Reported non-existence with evidence; asked whether to create fresh or search by description. Did NOT spawn a duplicate or invent a card. User had misremembered the id from a mental note, not from a real card.

## Related pitfalls already in the umbrella

- **"The `hermes kanban complete` errors silently on already-terminal-state tasks"** — when the task EXISTS but is `done`/`archived`/`blocked`, `complete` returns no-op without an error trace. Different from non-existence, same gotcha family.
- **"Standalone `hermes kanban daemon` is DEPRECATED"** — the dispatcher runs in the gateway; cards in `ready` should be picked up within 60s, not need manual daemon invocation.
- **"Promote blocked/dependent cards to `ready` manually"** + **"`--force` is partially effective"** — both about parent-status gates, not about non-existence.
