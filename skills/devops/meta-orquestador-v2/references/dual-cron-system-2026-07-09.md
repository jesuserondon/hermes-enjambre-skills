# Dual Cron System Discovery — 2026-07-09

## Context

During the MoA Run 2 audit (F1-02), we checked `hermes cron list` and found "No scheduled jobs", concluding cron jobs were absent. Later, while investigating how to inject 3 new cron jobs for the remediación, we discovered `~/.hermes/cron/jobs.json` with **16 jobs** (7 active, 9 paused). The real Hermes scheduler reads from `jobs.json`, NOT from the `hermes cron` CLI.

## Architecture

Hermes has TWO independent cron backends:

| Backend | Path | CLI | Status |
|---------|------|-----|--------|
| **Legacy scheduler** | `~/.hermes/cron/jobs.json` | N/A (direct file read/write) | 16 jobs (7 active, 9 paused) |
| **New CLI backend** | `~/.hermes/state/cron-scheduler.db` (0 bytes) | `hermes cron create/list/delete` | Empty (0 jobs) |

The `hermes cron create` command writes to the new backend (empty schemas in `cron-scheduler.db` and `cron-jobs.db`), while the running scheduler reads from `jobs.json` (legacy format). The two are NOT synchronized.

## Diagnostic command

Always check BOTH sources:

```bash
# Backend 1: New CLI
hermes cron list

# Backend 2: Legacy scheduler
python3 -c "
import json
d = json.load(open('/home/mentoria/.hermes/cron/jobs.json'))
for j in d['jobs']:
    print(f'  {j[\"name\"]:25s} enabled={str(j[\"enabled\"]):5s} state={j[\"state\"]:10s} script={j.get(\"script\",\"-\"):30s} schedule={j[\"schedule\"][\"expr\"]}')
"
```

## Lesson (R5/R33 cross-verification applied)

F1-02 (Cero cron jobs) was **partially wrong**: the CLI reported empty, but `jobs.json` had 16 jobs. The _new_ backend was empty, but the _legacy_ backend had active crons. Always verify with multiple independent sources before declaring system state.

## Implications

1. Adding cron jobs via `hermes cron create` does NOT add them to `jobs.json` — they go to the empty new backend.
2. The running scheduler uses `jobs.json`, so `hermes cron create` jobs never execute.
3. To inject jobs that actually run, write directly to `jobs.json` using the Python atomic-rename pattern (see `remediar_enjambre_P0.sh` from Antigravity).
4. The `hermes cron` CLI and the legacy scheduler are independent — they don't know about each other.
