# Sprint 3 Monitoring — Duplicate Cards & Premature Review (2026-07-09)

## Context
During Sprint 3 (Portal IA Deep Research), two cards with the same title "W2-CB: T19 MAX_ITERATIONS=6 + T20 Multi-modelo planning" were created:

- **t_a1bd8295** (created 19:23 UTC by strategist) — the original
- **t_2831c8a3** (created 20:36 UTC, source unknown) — the duplicate

## What happened
1. Both cards spawned simultaneously for code-builder
2. t_a1bd8295 detected t_2831c8a3 already running with heartbeats, self-completed with summary "DUPLICATE: card completada sin ejecutar trabajo — t_2831c8a3 (PID 198034) ya está implementando T19+T20"
3. t_2831c8a3 continued working and eventually completed with commit 74b6c2b
4. W2-REVIEW (t_01769fca) depended on t_a1bd8295. When t_a1bd8295 completed (as duplicate), the REVIEW was dispatched
5. The code-reviewer checked the working tree at 20:50 UTC, found no T19/T20 changes (because t_2831c8a3 hadn't written them yet — it started at 20:37, was still in analysis phase)
6. W2-REVIEW blocked with "needs-changes: T19+T20 NO implementados"
7. Minutes later t_2831c8a3 committed 74b6c2b with 70/70 tests including adaptive thresholds, multi-model planning, and planning_model column

## Root cause
Two independent card creation events produced the same title. The DAG linked REVIEW to the wrong parent (the duplicate-finished card, not the still-running real card).

## Diagnosis commands
```bash
# Detect duplicate titles
sqlite3 ~/.hermes/kanban.db "SELECT title, COUNT(*) FROM tasks WHERE title LIKE 'W%' GROUP BY title HAVING COUNT(*) > 1"

# Check which one has the real work
sqlite3 ~/.hermes/kanban.db "SELECT t.id, t.status, t.worker_pid, e.kind, e.created_at FROM tasks t JOIN task_events e ON e.task_id=t.id WHERE t.title LIKE '%W2-CB%' AND e.kind IN ('completed','timed_out') ORDER BY e.id"

# Check if parent worker is still running (premature review detection)
sqlite3 ~/.hermes/kanban.db "SELECT parent_id, status, worker_pid FROM tasks WHERE id IN (SELECT parent_id FROM task_links WHERE child_id='<REVIEW_ID>')"
```

## Recovery
- Unblock W2-REVIEW: the code exists in commit 74b6c2b
- Archive the duplicate card (t_2831c8a3 if t_a1bd8295 is already done, or vice versa)
- The original self-duplicate detection worked correctly but the DAG didn't account for it

## Key commit
```
74b6c2b T19+T20: MAX_ITERATIONS=6 adaptativo + multi-modelo gap audit
9 files changed, 397 insertions(+), 125 deletions(-)
```
