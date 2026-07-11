# Handler Infrastructure Fixes — FIX-CRIT-01/02/03

**Date:** 2026-07-09
**Source:** T-AUDIT-SKILLS-V2 (F3-01, F1-01, F1-02)
**Fix cards:** `t_166cf3d3` (CRIT-01), `t_6ce98284` (CRIT-02), `t_7d63c882` (CRIT-03)
**Worker:** code-builder

These three critical fixes were applied to the enjambre infrastructure. Any future worker patching handlers, cron jobs, or the event bus must know about them.

## FIX-CRIT-01: `hermes send telegram` → `hermes send --to telegram`

### Problem

4 handlers used `hermes send telegram <mensaje>` which is **incorrect syntax**. The correct command is `hermes send --to telegram <mensaje>`. As a result, **no Telegram notifications from handlers ever worked**.

### Files fixed

| Handler | Line | Incorrect | Correct |
|---|---|---|---|
| `on_card_stuck.py` | ~169 | `["hermes", "send", "telegram", report]` | `["hermes", "send", "--to", "telegram", report]` |
| `on_dispatcher_idle.py` | ~104 | same | same |
| `on_memory_pressure.py` | ~77 | same | same |
| `on_sprint_closed.py` | ~152 | same | same |

### Verification

```bash
grep -rn '"hermes", "send", "telegram"' ~/.hermes/handlers/ --include='*.py'
# → 0 occurrences (all fixed)

grep -rn '"hermes", "send", "--to", "telegram"' ~/.hermes/handlers/ --include='*.py'
# → 4 occurrences (one per handler)
```

### Root cause

The original author assumed `hermes send telegram` was a valid subcommand pattern, but `hermes send` requires `--to <target>` as a flag before the target name.

### When writing NEW handlers

Always verify the command syntax before writing:

```bash
hermes send --help
# → -t/--to TARGET  Destination channel
# → Example: hermes send --to telegram "deploy finished"
```

## FIX-CRIT-02: 3 cron jobs esenciales

### Problem

`hermes cron list` was empty (`cron_jobs.db` was 0 bytes). The auto-recovery system (event-bus, watcher, briefing) was **not scheduled** — only `docker system prune` existed in system crontab.

### Jobs registered

| Job | Schedule | Script | no_agent | Deliver |
|---|---|---|---|---|
| `enjambre-event-bus` | `*/2 * * * *` | `enjambre-event-bus-tick.sh` | yes | local |
| `kanban-watcher` | `*/5 * * * *` | `kanban-watcher.py` | yes | local |
| `enjambre-status-briefing` | `*/2 * * * *` | `enjambre-status-briefing.py` | yes | telegram |

### Registration pattern

Use the `cronjob()` tool, not `hermes cron create` CLI (which may not be in PATH):

```python
cronjob(
    action="create",
    name="enjambre-event-bus",
    schedule="*/2 * * * *",
    script="enjambre-event-bus-tick.sh",  # single filename only
    no_agent=True,
    deliver="local",
)
```

### Key detail: single script filename

The `cronjob().script` parameter expects a **single filename**. If the actual command is `python3 script.py tick`, create a wrapper script:

```bash
#!/bin/bash
cd ~/.hermes/scripts
python3 enjambre-event-bus.py tick
```

Save it as `enjambre-event-bus-tick.sh` and reference THAT in the cron job.

### Verification

```bash
cronjob(action="list")
# → Verify all 3 jobs appear with no_agent=True
```

**Note:** `~/.hermes/state/cron_jobs.db` at 0 bytes is a LEGACY DECOY — the real cron DB is managed by the gateway scheduler. Ignore it; use `cronjob(action="list")` instead.

## FIX-CRIT-03: HERMES_HOME profile path in event bus

### Problem

`enjambre-event-bus.py` resolved `KANBAN_DB` via `os.environ.get("HERMES_HOME", ...)`. When running from a profile session (e.g. `code-reviewer`), `HERMES_HOME` resolved to `~/.hermes/profiles/code-reviewer/` — where kanban.db doesn't exist. The event-bus silently saw zero events.

### Fix

Hardcode global paths:

```python
KANBAN_DB = "/home/mentoria/.hermes/kanban.db"
HANDLERS_DIR = "/home/mentoria/.hermes/handlers"
STATE_DIR = "/home/mentoria/.hermes/state"
```

### Why not keep `os.environ` resolution?

Because the event-bus is a **shared system component** that must work identically regardless of which profile's session spawns it. Profile-level `HERMES_HOME` isolation is correct for per-user data (memory, skills) but wrong for shared infrastructure (kanban board, handlers, state).

### Verification

```bash
# Force profile HERMES_HOME — event-bus must still read the GLOBAL DB
HERMES_HOME=~/.hermes/profiles/code-reviewer python3 ~/.hermes/scripts/enjambre-event-bus.py tick 2>&1 | head -3
# → Expected: processes events from /home/mentoria/.hermes/kanban.db (NOT profiles/...)
```

**Do NOT revert to dynamic HERMES_HOME resolution in the event-bus script** — even if a future refactor adds proper HERMES_HOME support. The event-bus is cross-profile by nature.
