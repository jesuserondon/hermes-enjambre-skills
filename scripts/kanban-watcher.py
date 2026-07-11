#!/usr/bin/env python3
"""
Self-managing kanban watcher for MentorIA.
Polls the kanban DB every 90s, detects newly-completed tasks assigned to enjambre
profiles, and writes a sticky file that the next mentor session can read to
auto-notify Jesús.

DESIGN: This script does NOT message Jesús directly. It writes a JSON state file
with newly-finished tasks. The MentorIA orchestrator (running as a separate
process / session) reads the file on its next turn and crafts the user-facing
message. Keeps the script side-effect free (no Telegram calls, no DB writes).

Why poll, not webhook: the dispatcher doesn't expose webhooks. Polling is the
lowest-risk path. 90s = balances latency vs. resource use.

CRITICAL SERVICES: this script is part of the enjambre self-management layer.
If it dies silently, the user stops hearing about completions. Log to
~/.hermes/kanban/watcher.log on every iteration.

R7-FEATURE (2026-07-01): auto_complete_finished_workers().
Safety net: when a worker process exits with code 0 (success) but the task
is still in 'running' (kanban_complete wasn't called or failed), the watcher
auto-transitions it to 'done'. This prevents zombie tasks that clog the
dispatcher. Uses heuristics since the exit code cannot be recovered after
the process is reaped: if PID is dead AND the current task_run has outcome
'completed' OR (outcome is null AND heartbeat was recent AND no error),
assume clean exit and auto-complete.

BUGFIX 2026-06-14 (3 issues found by root-cause audit, user reported accumulation):
  1. pending_notify was never aged out — old items sat in the queue forever.
     Now we drop anything in pending_notify whose completed_at is older than
     PENDING_TTL_HOURS (24h by default).
  2. The first run after a long downtime pulled the entire history of done
     tasks (e.g. 2026-06-11 13:38 logged 21 stale tasks at once). Now even on
     cold start we restrict to the last PENDING_TTL_HOURS window.
  3. completed_at is stored as a unix-epoch INTEGER, but last_poll was an ISO
     8601 string — so the WHERE comparison `completed_at > '<iso>'` silently
     never matched anything once last_poll was set. We now keep last_poll
     as a unix-epoch int and use it consistently.
"""
from __future__ import annotations
import json
import sqlite3
import time
import sys
from pathlib import Path
from datetime import datetime, timezone

KANBAN_DB = Path.home() / ".hermes" / "kanban.db"
STATE_FILE = Path.home() / ".hermes" / "kanban" / "watcher_state.json"
LOG_FILE = Path.home() / ".hermes" / "kanban" / "watcher.log"
POLL_INTERVAL_SEC = 90
# Anything older than this is considered stale and dropped from pending_notify
# (and excluded from the cold-start fetch). 24h matches the spec for MentorIA's
# daily task-summary cadence.
PENDING_TTL_HOURS = 24

ENJAMBRE_PROFILES = {
    "strategist", "code-builder", "code-reviewer", "test-writer",
    "qa", "qa-visual", "researcher", "maintainer", "km-agent",
    "glm-dev",
    "inbox-triage", "orchestrator", "ops-watch",
}

# ── Routing condicional: tareas frontend/UI → glm-dev (T6b/T6c) ──────────
# GLM-5.2 es #1 worldwide en Frontend Coding (Z.AI).
# Requiere >=2 keywords frontend en el body de la card para rutear.

FRONTEND_KEYWORDS = [
    'react', 'vue', 'angular', 'svelte', 'tailwind', 'css',
    'scss', 'styled-components', 'ui', 'frontend', 'componente',
    'página', 'landing', 'dashboard', 'sidebar', 'navbar',
    'modal', 'responsive', 'mobile-first', 'design system',
]


def should_route_to_glm_dev(body: str) -> bool:
    """Requiere >=2 keywords frontend para rutear a glm-dev."""
    body_lower = body.lower()
    matches = sum(1 for kw in FRONTEND_KEYWORDS if kw in body_lower)
    return matches >= 2


def apply_frontend_routing() -> int:
    """Routing condicional: reasigna tasks code-builder → glm-dev si >=2 keywords frontend.

    Pensado para ejecutarse ANTES del dispatch loop (hermes kanban dispatch).
    Solo toca tasks en status='ready' con assignee='code-builder'.
    Retorna cuántas tasks fueron rerouteadas.
    """
    if not KANBAN_DB.exists():
        return 0
    try:
        with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT id, title, body FROM tasks
                   WHERE status = 'ready' AND assignee = 'code-builder'"""
            ).fetchall()
    except sqlite3.Error as e:
        log(f"routing DB error: {e}")
        return 0

    rerouted = 0
    for row in rows:
        body = (row["body"] or "") + " " + (row["title"] or "")
        if should_route_to_glm_dev(body):
            try:
                with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
                    conn.execute(
                        "UPDATE tasks SET assignee = 'glm-dev' WHERE id = ? AND status = 'ready'",
                        (row["id"],),
                    )
                    conn.commit()
                log(f"routed {row['id']} → glm-dev: {row['title'][:80]}")
                rerouted += 1
            except sqlite3.Error as e:
                log(f"routing UPDATE error for {row['id']}: {e}")
    return rerouted


def pid_alive(pid):
    """Check if a process is alive via /proc/<pid>/."""
    if pid is None or pid <= 0:
        return False
    return Path("/proc/{}".format(pid)).exists()


def auto_complete_finished_workers():
    """R7 safety net: auto-transition tasks to 'done' when the worker process
    has exited (PID dead) but the task is still in 'running'.

    This catches the case where a worker finishes successfully (exit 0) but
    fails to call kanban_complete (crash after work, API error, etc.).

    Heuristics (exit code cannot be recovered after process is reaped):
      - If task_runs has outcome='completed' for the current run -> auto-complete
      - If outcome is null AND heartbeat was <10min ago AND no error -> auto-complete
      - If outcome is 'crashed'/'timed_out'/'failed' -> leave for stuck detector
      - If outcome is null AND heartbeat stale -> leave for stuck detector (zombie)

    Returns count of tasks auto-completed.
    """
    if not KANBAN_DB.exists():
        return 0

    ahora = int(time.time())
    STALE_HB_THRESHOLD = 10 * 60  # 10 min: heartbeat older than this = stale

    try:
        with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT id, title, assignee, worker_pid,
                          last_heartbeat_at, last_failure_error,
                          current_run_id, consecutive_failures
                   FROM tasks
                   WHERE status = 'running'
                     AND worker_pid IS NOT NULL"""
            ).fetchall()
    except sqlite3.Error as e:
        log("auto_complete DB error: {}".format(e))
        return 0

    completed = 0
    for row in rows:
        if pid_alive(row["worker_pid"]):
            continue  # Worker still running, not a zombie

        # PID is dead. Decide whether to auto-complete or leave for stuck detector.
        run_outcome = None
        run_id = row["current_run_id"]
        if run_id:
            try:
                with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
                    conn.row_factory = sqlite3.Row
                    r = conn.execute(
                        "SELECT outcome FROM task_runs WHERE id = ?", (run_id,)
                    ).fetchone()
                    if r:
                        run_outcome = r["outcome"]
            except sqlite3.Error:
                pass  # Can't determine run outcome, use heuristics below

        has_error = bool(row["last_failure_error"])
        cf = row["consecutive_failures"] or 0
        hb_age = ahora - (row["last_heartbeat_at"] or 0)

        # Decision matrix:
        should_complete = False
        reason = ""

        if run_outcome == "completed":
            should_complete = True
            reason = "run outcome=completed, task not marked done"
        elif run_outcome in ("crashed", "timed_out", "failed", "spawn_failed", "gave_up"):
            # Known failure outcome — leave for stuck detector
            continue
        elif run_outcome is None and not has_error and cf == 0 and hb_age < STALE_HB_THRESHOLD:
            # No failure recorded, recent heartbeat, clean state -> assume exit 0
            should_complete = True
            reason = "pid dead, no error, cf=0, recent heartbeat ({}min ago)".format(hb_age // 60)
        else:
            # Stale heartbeat or has errors — leave for stuck detector
            continue

        if should_complete:
            try:
                with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
                    now_ts = int(time.time())
                    conn.execute(
                        """UPDATE tasks
                           SET status = 'done',
                               completed_at = ?,
                               worker_pid = NULL,
                               claim_lock = NULL,
                               claim_expires = NULL,
                               current_run_id = NULL
                           WHERE id = ? AND status = 'running'""",
                        (now_ts, row["id"]),
                    )
                    # Also close the run
                    if run_id:
                        conn.execute(
                            """UPDATE task_runs
                               SET status = 'done',
                                   ended_at = ?,
                                   outcome = 'completed'
                               WHERE id = ? AND status = 'running'""",
                            (now_ts, run_id),
                        )
                    conn.commit()
                completed += 1
                log("auto_complete: {} -> done ({})".format(row["id"], reason))
            except sqlite3.Error as e:
                log("auto_complete UPDATE error for {}: {}".format(row["id"], e))

    if completed:
        log("auto_complete_finished_workers: {} task(s) auto-completed".format(completed))

    return completed


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"[{ts}] {msg}"
    print(line, file=sys.stderr)
    try:
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {"seen_done_ids": [], "last_poll": None, "pending_notify": []}
    try:
        state = json.loads(STATE_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return {"seen_done_ids": [], "last_poll": None, "pending_notify": []}
    # Defensive defaults so we don't KeyError on a partially-written state file.
    state.setdefault("seen_done_ids", [])
    state.setdefault("last_poll", None)
    state.setdefault("pending_notify", [])
    return state


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, default=str))


def _normalize_last_poll(state: dict) -> int | None:
    """Return last_poll as a unix-epoch integer (seconds).

    Pre-fix, the file stored it as an ISO 8601 string. SQLite's
    `completed_at > '<iso>'` comparison with a numeric column silently
    returns nothing useful, so the watcher effectively stopped queueing
    anything after the first successful run. Accept both shapes.
    """
    raw = state.get("last_poll")
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return int(raw)
    if isinstance(raw, str):
        # ISO 8601 with possible trailing 'Z' or '+00:00'
        try:
            cleaned = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
            dt = datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            log(f"could not parse last_poll={raw!r}; treating as cold start")
            return None
    return None


def _prune_pending(state: dict, now_ts: int) -> int:
    """Drop pending_notify entries older than PENDING_TTL_HOURS. Returns count removed."""
    ttl_seconds = PENDING_TTL_HOURS * 3600
    cutoff = now_ts - ttl_seconds
    before = len(state.get("pending_notify", []))
    kept = []
    for t in state.get("pending_notify", []):
        ca = t.get("completed_at")
        # completed_at may be int (epoch) or str (legacy ISO). Coerce.
        if isinstance(ca, str):
            try:
                ca_clean = ca.replace("Z", "+00:00") if ca.endswith("Z") else ca
                ca_ts = int(datetime.fromisoformat(ca_clean).timestamp())
            except ValueError:
                ca_ts = 0
        elif isinstance(ca, (int, float)):
            ca_ts = int(ca)
        else:
            ca_ts = 0
        if ca_ts >= cutoff:
            kept.append(t)
        else:
            log(f"pruned stale pending_notify entry {t.get('id')} "
                f"(completed_at={ca}, age>={PENDING_TTL_HOURS}h)")
    state["pending_notify"] = kept
    return before - len(kept)


def fetch_newly_done(state: dict, now_ts: int) -> list[dict]:
    """Return tasks that are status=done, enjambre-assigned, and within the TTL window.

    Cold-start behaviour: even on first run, restrict to the last
    PENDING_TTL_HOURS so we don't dump weeks of history into pending_notify.
    """
    if not KANBAN_DB.exists():
        log(f"kanban DB not found at {KANBAN_DB}")
        return []

    seen = set(state.get("seen_done_ids", []))
    # Always cap the window at the TTL — never look further back than that.
    ttl_seconds = PENDING_TTL_HOURS * 3600
    age_cutoff_ts = now_ts - ttl_seconds
    # Use the more recent of (last_poll, age_cutoff_ts) so we still avoid
    # re-fetching tasks we've already seen, but never go behind the TTL.
    last_poll_ts = _normalize_last_poll(state)
    if last_poll_ts is not None and last_poll_ts > age_cutoff_ts:
        cursor_ts = last_poll_ts
    else:
        cursor_ts = age_cutoff_ts

    placeholders = ",".join("?" * len(ENJAMBRE_PROFILES))
    try:
        with sqlite3.connect(str(KANBAN_DB), timeout=5) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                f"""
                SELECT id, title, assignee, status, completed_at, result
                FROM tasks
                WHERE status = 'done'
                  AND assignee IN ({placeholders})
                  AND completed_at > ?
                ORDER BY completed_at ASC
                """,
                (*ENJAMBRE_PROFILES, cursor_ts),
            ).fetchall()
    except sqlite3.Error as e:
        log(f"DB error: {e}")
        return []

    new_done = []
    for row in rows:
        if row["id"] in seen:
            continue
        new_done.append({
            "id": row["id"],
            "title": row["title"],
            "assignee": row["assignee"],
            "completed_at": int(row["completed_at"]) if row["completed_at"] is not None else None,
            "result_preview": (row["result"] or "")[:200],
        })
    return new_done


def tick() -> int:
    state = load_state()
    now_ts = int(datetime.now(timezone.utc).timestamp())

    # 0) Apply frontend routing (reassign code-builder → glm-dev if ≥2 frontend keywords)
    # MUST run before fetch_newly_done so any newly-routed task is detected as "done" properly.
    try:
        routed = apply_frontend_routing()
        if routed:
            log(f"frontend routing: reassigned {routed} task(s) code-builder → glm-dev")
    except Exception as e:
        log(f"frontend routing ERROR (non-fatal): {e}")

    # 0b) R7: Auto-complete tasks where worker exited (PID dead) but task still 'running'
    try:
        autocompleted = auto_complete_finished_workers()
        if autocompleted:
            log(f"auto-complete: {autocompleted} task(s) transitioned running→done (worker exited clean)")
    except Exception as e:
        log(f"auto_complete ERROR (non-fatal): {e}")

    # 1) Always age out stale entries first, before adding anything new.
    pruned = _prune_pending(state, now_ts)

    # 2) Fetch new work, respecting the TTL window.
    new_done = fetch_newly_done(state, now_ts)

    # 3) Persist last_poll as a unix-epoch int (the canonical form going forward).
    state["last_poll"] = now_ts

    if not new_done:
        # Still need to save the prune + last_poll.
        save_state(state)
        if pruned:
            log(f"pruned {pruned} stale pending_notify entr(ies); nothing new")
        return 0

    state["pending_notify"].extend(new_done)
    for t in new_done:
        if t["id"] not in state["seen_done_ids"]:
            state["seen_done_ids"].append(t["id"])
    state["seen_done_ids"] = state["seen_done_ids"][-500:]
    save_state(state)
    log(f"queued {len(new_done)} newly-done task(s) for MentorIA notification: "
        f"{[t['id'] for t in new_done]}"
        + (f" (also pruned {pruned} stale)" if pruned else ""))
    return len(new_done)


def main() -> int:
    # Detect cron / non-tty invocation: in cron context (no TTY), default to a
    # single tick so the script terminates and delivers stdout. This is the
    # canonical pattern for cron-driven pollers: daemon mode is opt-in via the
    # explicit "daemon" arg, so a misconfigured cron doesn't hang for 120s.
    is_cron = not sys.stdout.isatty() and not sys.stderr.isatty()
    explicit_once = len(sys.argv) > 1 and sys.argv[1] == "once"
    explicit_daemon = len(sys.argv) > 1 and sys.argv[1] == "daemon"
    log("watcher started")
    if explicit_once or (is_cron and not explicit_daemon):
        return tick()
    try:
        while True:
            tick()
            time.sleep(POLL_INTERVAL_SEC)
    except KeyboardInterrupt:
        log("watcher stopped by user")
        return 0


if __name__ == "__main__":
    sys.exit(main())
