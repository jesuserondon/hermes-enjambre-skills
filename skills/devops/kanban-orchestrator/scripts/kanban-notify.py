#!/usr/bin/env python3
"""
Kanban completion notifier (zero-LLM, zero-token) — REFERENCE IMPLEMENTATION.

Consumes ~/.hermes/kanban/watcher_state.json[pending_notify], formats a short
Telegram message, sends it via `hermes send`, and clears the queue.

This is the canonical Script B for the "watcher + notifier" two-script
architecture (see kanban-orchestrator SKILL.md pitfall "The watcher + notifier
is a TWO-script architecture"). Pair with kanban-watcher.py (Script A).

DESIGN:
- No LLM call. No skill loading. No token cost.
- Silent when pending_notify is empty (exit 0, no output).
- Idempotent: if sending fails, items stay in the queue for the next tick.
- Uses an O_EXCL lock file to prevent two crons from sending the same msg.
- Stale-lock recovery: if the lock is >5min old, treat it as dead and proceed.
- Compatible with cron in `no_agent` mode + `deliver: local` (the local delivery
  writes our stdout to disk; we don't produce stdout unless we sent a message,
  to avoid noisy cron output logs).

CUSTOMIZATION FOR OTHER PIPELINES:
- Change STATE_FILE to your data collector's output path
- Change MAX_PER_RUN to control batching (default 5)
- Change MAX_AGE_HOURS to your staleness threshold (default 24h)
- Change `format_message()` to your message template
- Change the target in `send_via_hermes()` (--to telegram | discord:#channel | etc.)
- Find available targets with: `hermes send --list`

USAGE:
  python3 ~/.hermes/scripts/kanban-notify.py        # cron context: silent if empty
  python3 ~/.hermes/scripts/kanban-notify.py --debug  # print internal state, no send
"""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# === CUSTOMIZE THESE FOR YOUR PIPELINE ===
STATE_FILE = Path.home() / ".hermes" / "kanban" / "watcher_state.json"
LOCK_FILE = Path.home() / ".hermes" / "kanban" / "notify.lock"
TARGET = "telegram"  # or "discord:#channel", etc. See `hermes send --list`
MAX_PER_RUN = 5  # split into multiple sends if more
MAX_AGE_HOURS = 24  # only notify items completed in the last 24h
# ==========================================


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    print(f"[{ts}] {msg}", file=sys.stderr)


def acquire_lock() -> bool:
    """Atomic lock via O_EXCL. Prevents two crons from sending the same msg twice."""
    try:
        fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        # Stale lock? Check age
        try:
            age = time.time() - LOCK_FILE.stat().st_mtime
            if age > 300:  # 5 min stale lock = previous run died
                LOCK_FILE.unlink()
                return acquire_lock()
        except OSError:
            pass
        return False


def release_lock() -> None:
    try:
        LOCK_FILE.unlink()
    except OSError:
        pass


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {"pending_notify": [], "seen_done_ids": [], "last_poll": None}
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return {"pending_notify": [], "seen_done_ids": [], "last_poll": None}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, default=str))
    tmp.replace(STATE_FILE)  # atomic on POSIX


def filter_fresh(items: list) -> list:
    """Drop items older than MAX_AGE_HOURS (in case TTL didn't catch them)."""
    cutoff = time.time() - MAX_AGE_HOURS * 3600
    fresh = []
    for t in items:
        ca = t.get("completed_at")
        if isinstance(ca, (int, float)) and ca >= cutoff:
            fresh.append(t)
    return fresh


def format_message(items: list) -> str:
    """Format up to MAX_PER_RUN items as a single message."""
    lines = []
    for t in items:
        title = (t.get("title") or "").strip()
        assignee = t.get("assignee", "?")
        if len(title) > 80:
            title = title[:77] + "..."
        lines.append(f"✅ Tarea completada: {assignee} → {title}")
    return "\n\n".join(lines)


def send_via_hermes(message: str) -> bool:
    """Call `hermes send --to <target>` with the message. Returns True on success."""
    try:
        result = subprocess.run(
            ["hermes", "send", "--to", TARGET, message],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return True
        log(f"hermes send failed (rc={result.returncode}): {result.stderr.strip()[:200]}")
        return False
    except subprocess.TimeoutExpired:
        log("hermes send timed out after 30s")
        return False
    except FileNotFoundError:
        log("hermes CLI not found in PATH")
        return False
    except Exception as e:
        log(f"hermes send exception: {e}")
        return False


def main() -> int:
    debug = "--debug" in sys.argv
    if debug:
        state = load_state()
        print(json.dumps({
            "pending_count": len(state.get("pending_notify", [])),
            "pending_items": state.get("pending_notify", []),
        }, indent=2))
        return 0

    if not acquire_lock():
        return 0  # another tick is running; bail
    try:
        state = load_state()
        pending = state.get("pending_notify", [])
        if not pending:
            return 0  # silent

        fresh = filter_fresh(pending)
        if not fresh:
            # Everything is stale; prune and exit
            state["pending_notify"] = []
            save_state(state)
            return 0

        # Process in chunks of MAX_PER_RUN
        for chunk_start in range(0, len(fresh), MAX_PER_RUN):
            chunk = fresh[chunk_start:chunk_start + MAX_PER_RUN]
            msg = format_message(chunk)
            if send_via_hermes(msg):
                # Remove sent items from queue
                sent_ids = {t["id"] for t in chunk}
                state["pending_notify"] = [
                    t for t in state["pending_notify"] if t.get("id") not in sent_ids
                ]
                save_state(state)
                log(f"sent {len(chunk)} notification(s) to {TARGET}")
            else:
                log(f"send failed; {len(state['pending_notify'])} item(s) remain for retry")
                break

        return 0
    finally:
        release_lock()


if __name__ == "__main__":
    sys.exit(main())
