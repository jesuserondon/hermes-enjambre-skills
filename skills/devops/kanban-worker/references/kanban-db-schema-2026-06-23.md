# Kanban DB — Canonical Schema & Status Query Reference

> **Source of truth for `~/.hermes/kanban.db` as of 2026-06-23.**
> Verified during session: user asked "Estatus?" → 3+ tool calls triangulated the right DB path, table name, and date column. This file exists so the next session finds it in 1.

## The 3 decoy paths (only ONE has data)

| Path | Bytes | Why it exists |
|---|---|---|
| `~/.hermes/kanban.db` | **3,276,800 (LIVE)** | The real database. **Read this.** |
| `~/.hermes/kanban/kanban.db` | 0 (empty) | Legacy / abandoned path. |
| `~/.hermes/profiles/default/kanban.db` | does not exist | Logical-looking path that does not exist. |

**Discovery recipe (≤10s):**
```bash
ls -la ~/.hermes/kanban.db ~/.hermes/kanban/ ~/.hermes/profiles/default/kanban.db 2>&1
# The 3.2 MB file is the one.
```

**Verification that it's a real SQLite DB (not a 0-byte stub):**
```bash
file ~/.hermes/kanban.db
# Expect: "SQLite 3.x database, last written using SQLite version 3050004, ..."
```

## Tables in the live DB

```
tasks
task_links
task_comments
sqlite_sequence
task_events
task_runs
task_attachments
kanban_notify_subs
```

**Gotcha:** the table is `tasks`, NOT `cards` (the table name `cards` is from older docs / some skill frontmatter and produces `Error: in prepare, no such table: cards`).

## `tasks` schema (canonical, 2026-06-23)

```sql
CREATE TABLE tasks (
    id                   TEXT PRIMARY KEY,       -- 't_<hex>'
    title                TEXT NOT NULL,
    body                 TEXT,
    assignee             TEXT,                   -- profile name (e.g. 'code-builder', 'qa')
    status               TEXT NOT NULL,          -- see enum below
    priority             INTEGER DEFAULT 0,      -- int, not 'high'/'low' string
    created_by           TEXT,
    created_at           INTEGER NOT NULL,       -- unix seconds
    started_at           INTEGER,
    completed_at         INTEGER,                -- unix seconds (NULL if not done)
    workspace_kind       TEXT NOT NULL DEFAULT 'scratch',
    workspace_path       TEXT,
    branch_name          TEXT,
    claim_lock           TEXT,
    claim_expires        INTEGER,
    tenant               TEXT,
    result               TEXT,                   -- JSON-ish handoff metadata
    idempotency_key      TEXT,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,  -- circuit-breaker counter
    worker_pid           INTEGER,                -- PID of the spawned worker process
    -- ... (additional session/heartbeat columns truncated — verify with `.schema tasks`)
);
```

**Indices:** `sqlite_autoindex_tasks_1`, `idx_tasks_assignee_status`, `idx_tasks_status`, `idx_tasks_tenant`, `idx_tasks_idempotency`, `idx_tasks_session_id`.

## `status` enum (observed values)

```
done              -- terminal success
cancelled         -- manually cancelled
archived          -- swept by night-recovery / cleanup
running           -- worker actively working
blocked           -- blocked on error or decision
ready             -- queued, dispatcher will pick up
review-required   -- awaiting human/code-reviewer approval
queued            -- pre-dispatch
```

**Quick health check:**
```bash
sqlite3 ~/.hermes/kanban.db "SELECT status, COUNT(*) FROM tasks GROUP BY status ORDER BY 2 DESC;"
# 2026-06-23 example:
#   done|333
#   archived|69
#   (nothing else = enjambre idle)
```

## Date columns — `updated_at` does NOT exist

**Critical gotcha:** there is no `updated_at` column on `tasks`. Common wrong query:
```sql
SELECT * FROM tasks ORDER BY updated_at DESC LIMIT 20;
-- Error: in prepare, no such column: updated_at
```

**Correct queries for "recent activity":**
```sql
-- "What just happened?"
SELECT id, status, assignee, datetime(created_at,'unixepoch') AS created,
       datetime(completed_at,'unixepoch') AS completed
FROM tasks ORDER BY created_at DESC LIMIT 20;

-- "What's been touched in the last hour?"
SELECT id, status, assignee
FROM tasks
WHERE created_at > strftime('%s','now','-1 hour')
   OR completed_at > strftime('%s','now','-1 hour')
ORDER BY GREATEST(IFNULL(completed_at,0), created_at) DESC;
```

## Worked status-query patterns

### 1. "Is the enjambre idle?"
```bash
sqlite3 ~/.hermes/kanban.db "SELECT status, COUNT(*) FROM tasks GROUP BY status;"
# If only done/cancelled/archived → idle.
# Anything in running/ready/blocked/review-required → activity.
```

### 2. "What's stuck or failing?"
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT id, assignee, status, consecutive_failures AS cf, worker_pid
FROM tasks
WHERE status IN ('running','blocked','ready','review-required')
  AND (worker_pid IS NOT NULL OR consecutive_failures > 0)
ORDER BY consecutive_failures DESC, status
LIMIT 15;"
```

### 3. "What did profile X ship recently?"
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT id, title, datetime(completed_at,'unixepoch') AS done_at
FROM tasks
WHERE assignee = 'code-builder' AND status = 'done'
ORDER BY completed_at DESC LIMIT 10;"
```

### 4. "What are the parent/child dependencies?"
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT child_id, parent_id FROM task_links
WHERE child_id IN ('t_xxx','t_yyy') OR parent_id IN ('t_xxx','t_yyy')
ORDER BY child_id;"
-- Schema: (parent_id, child_id), NOT (parent_task_id, child_task_id)
```

### 5. "Why is this card blocked?"
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT t.id, t.assignee, t.status,
       (SELECT substr(payload,1,200) FROM task_events
        WHERE task_id=t.id AND kind='blocked'
        ORDER BY created_at DESC LIMIT 1) AS last_block_reason
FROM tasks t WHERE t.status='blocked' LIMIT 5;"
```

### 6. Sprint throughput (last N hours)
```bash
sqlite3 ~/.hermes/kanban.db "
SELECT assignee,
       SUM(status='done') AS done,
       SUM(status='archived') AS archived,
       SUM(status='blocked') AS blocked,
       SUM(status='running') AS running
FROM tasks
WHERE created_at > strftime('%s','now','-24 hour')
GROUP BY assignee ORDER BY done DESC;"
```

## Related state files (paths to check during status)

| File | What it tells you |
|---|---|
| `~/.hermes/state/agent-pulse.json` | Snapshot of running/blocked/ready counts. Cheap but has 1-3min drift. |
| `~/.hermes/state/active_plan.json` | Project phase plan (e.g. `Ebook Tu Mente Sabia` v3.4.0). |
| `~/.hermes/state/agent-intervention-needed.json` | Empty `[]` = nothing to do. Non-empty = pending Nivel 2/3. |
| `~/.hermes/state/enjambre-heartbeat.log` | Last lines: "gateway vivo (PID X)" + "Kanban DB sin escribir hace Ns". |
| `~/.hermes/state/enjambre-auto-repair.log` | R-2 / R-11 actions applied. |
| `~/.hermes/cron/output/<job_id>/*.md` | Per-cron-run transcript. Look here for "what did the LLM-pulse say at 03:42?" |

## Session gotcha: ebook "status" check returns 404 with valid HTML

`curl http://127.0.0.1:3005/api/health` returns a 200/404 page from Next.js (it returns the `_not-found` page HTML with HTTP 200 when no route matches). Better health probe:
```bash
curl -s -o /dev/null -w "%{http_code}\n" --max-time 3 http://127.0.0.1:3005/
# 200 = server alive, regardless of route
```

For the real ebook service health, the systemd service is `tms-ebooks.service` (Restart=always, port 3005). Check with:
```bash
systemctl --user is-active tms-ebooks.service
```

## Lesson summary (encoded)

1. **Three paths, one truth.** `~/.hermes/kanban.db` is the only live DB; the other two are decoys.
2. **Table is `tasks`, not `cards`.**
3. **Date column is `created_at` / `completed_at`, not `updated_at`.**
4. **Status query = `GROUP BY status` first, then drill into non-terminal states.**
5. **For "what just happened" across the whole system**, combine `agent-pulse.json` (cheap overview) + `kanban.db` (authoritative count) + last 3 cron output files (per-job transcript).
