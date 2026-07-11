# Cron Patterns — LLM-driven vs no-agent

## Two distinct modes

| Mode | Best for | Token cost | Output channel |
|---|---|---|---|
| **LLM-driven** (`--prompt "..."`) | Briefings, research, content generation, anything needing reasoning | 1+ LLM calls per run | Telegram by default |
| **no-agent** (`--script` + `--no-agent`) | Health checks, monitoring, file watchers, anything scriptable | 0 tokens | stdout → Telegram (only if non-empty) |

Pick the cheaper one. A heartbeat "is n8n up?" check should always be no-agent.

## LLM-driven pattern

```bash
hermes cron create \
  --name "briefing-matutino" \
  --schedule "0 7 * * *" \
  --prompt "Investiga las últimas 24h en marketing digital, AI/automation y educación online. Resume 3-5 puntos clave por categoría. Sé conciso, máximo 300 palabras total." \
  --skills research,web \
  --deliver origin
```

**Critical constraints for LLM cron prompts:**
- Must be **self-contained** — the worker session has no chat context
- Must list which **skills to load** via `--skills` (the worker won't auto-infer)
- Must specify **output format** in the prompt (length, structure, tone)
- Must specify **delivery target** — `deliver=origin` is the user's home Telegram

## no-agent pattern (watchdog)

```bash
# Script at /home/<user>/scripts/server_watchdog.sh
#!/bin/bash
ALERTS=""

# Docker containers down
DOWN=$(docker ps -f "status=exited" --format "{{.Names}}" 2>/dev/null)
[ -n "$DOWN" ] && ALERTS+="🐳 Caídos: $DOWN\n"

# Disk usage
DISK=$(df -h / | tail -1 | awk '{print $5}' | tr -d '%')
[ "$DISK" -gt 85 ] && ALERTS+="💾 Disco al ${DISK}%\n"

# n8n health
curl -sf -m 5 http://192.168.1.108:5678/healthz > /dev/null || \
  ALERTS+="🔧 n8n local DOWN\n"

# Backup age
LAST_BK=$(ls -t ~/backups/*.tar.gz 2>/dev/null | head -1)
[ -z "$LAST_BK" ] || [ $(find "$LAST_BK" -mtime +1 2>/dev/null | wc -l) -gt 0 ] && \
  ALERTS+="📦 Backup viejo\n"

[ -n "$ALERTS" ] && printf "🚨 *ALERTAS SERVIDOR*\n%s" "$ALERTS"
# Empty stdout = SILENT. That's correct watchdog behavior.

# Register
hermes cron create \
  --name "server-watchdog" \
  --schedule "0 * * * *" \
  --script server_watchdog.sh \
  --no-agent \
  --deliver origin
```

**Watchdog golden rule:** empty stdout = no message. Don't "fix" silence by adding `echo "ok"` — that defeats the pattern. The cron framework only delivers non-empty output.

## Common schedule strings

| Cron | Meaning |
|---|---|
| `0 * * * *` | Every hour on the hour |
| `0 */2 * * *` | Every 2 hours |
| `0 7 * * *` | Daily at 07:00 |
| `0 3 * * *` | Daily at 03:00 (low-traffic window) |
| `0 18 * * 5` | Fridays at 18:00 |
| `0 0 1 * *` | First of the month at 00:00 |
| `*/15 * * * *` | Every 15 minutes (use sparingly) |

## Cron management

```bash
hermes cron list                # all jobs (look at "Last run" + "error" columns)
hermes cron run <id>            # execute immediately (test)
hermes cron pause <id>          # pause without deleting
hermes cron resume <id>         # resume
hermes cron update <id> --prompt "new prompt"  # edit
hermes cron remove <id>         # delete permanently
hermes cron tail <id>           # follow recent output
```

## Verification recipe — "is my cron actually running?"

A cron that is registered but silently broken is the worst kind of cron (the user only finds out by absence). **Run this checklist after creating any cron job, and at the start of any session that depends on a cron being alive.**

```bash
# 1. Confirm the job is registered
hermes cron list | grep <job-name>
# Expect: a row with [active] and a recent "Last run" timestamp.

# 2. Confirm the last run was OK (not errored)
hermes cron list | grep -E "Last run.*ok|Last run.*error"
# "ok" is the only acceptable state. "error" means the script ran but failed.

# 3. Confirm the script actually does its work (for no-agent crons)
tail -5 <log-file>             # e.g. tail -5 ~/.hermes/kanban/watcher.log
# Expect: lines newer than the last "Last run" timestamp, with content.

# 4. Force a tick if you want immediate confirmation (no waiting for the schedule)
hermes cron run <job_id>
# Then re-check the log/state file.

# 5. For LLM-driven crons, check that the latest output was delivered
hermes cron tail <job_id>      # shows recent output files
```

**Common failure modes and their signature:**
- `[active]` but `Last run: ... error: Script not found: /home/.../python3 .../my-script.py once` → the `--script` arg has a path-with-command pattern; **fix: use just the bare filename, e.g. `--script my-script.py`**, not `--script "python3 /path/my-script.py once"`. See Gotcha 1 below.
- `[active]` but `Last run` is hours/days old despite the schedule saying it should run more often → the dispatcher is wedged; restart the gateway: `hermes gateway restart` (Level 3 → ask user first).
- `[active]` and `Last run: ok` but the script's side-effect is missing (file not written, message not sent) → the script exited 0 but did nothing; usually a path or env issue inside the script. Re-run with `hermes cron run <id>` and capture stderr.

## Gotchas

- **`--script` must be a bare filename, not a path-with-command (2026-06-15, silent-failure trap).** `--script server_watchdog.sh` works. `--script /home/mentoria/.hermes/scripts/server_watchdog.sh` is rejected with `"Script path must be relative to ~/.hermes/scripts/. Got absolute or home-relative path"`. **The worst variant:** `--script "python3 /home/mentoria/.hermes/scripts/kanban-watcher.py once"` is **silently accepted** but fails every tick with `Script not found` — the cron framework treats the whole string as a filename and can't find it. Symptom: the cron shows `[active]`, `Last run: ok` is wrong, and the user only finds out by absence. **Rule: always `--script <bare-name>.sh` or `--script <bare-name>.py`.** To pass arguments, use the script's own config or env vars, NOT the `--script` arg.

- **A no-agent cron script that can ALSO run as a daemon MUST auto-detect TTY and default to single-tick (2026-06-15, the cron-vs-daemon gotcha, Bug 7 in `kanban-orchestrator/references/kanban-watcher-bugs.md`).** If a script's `main()` enters `while True: tick(); sleep(N)` when called with no args, and the cron recipe is `--script <bare-name>.py` (no args possible — the cron CLI doesn't support passing args), then **every cron tick runs the daemon loop, hangs forever, and gets killed at the cron timeout (120s by default)**. The watcher's `last_poll` moves forward (because `tick()` ran once before the script hung), and the user gets `Script timed out after 120s` errors. **The fix pattern is in the script, not the cron recipe:** auto-detect cron context with `is_cron = not sys.stdout.isatty() and not sys.stderr.isatty()` and default to a single `tick()` + `return`; daemon mode is opt-in via an explicit `daemon` arg. **Smoke-test rule:** when you write a script that will run as a no-agent cron, ALWAYS test it exactly as the cron will invoke it: `python3 <script>` with no args, no TTY (e.g. `python3 <script> | cat`). If that hangs, the script will hang in cron. The `python3 <script> once` test is NOT sufficient — it doesn't match the cron's invocation. This bug is silent: the cron log shows `last_status: error` and the script log shows only the first line ("watcher started"), but the user only finds out by absence (no completion notifications).

- **Lapsed runs are NOT auto-retried.** If a job fails because the model was down, you have to run it manually.

- **`--no-agent` jobs can't use skills** — the script is the worker. If you need reasoning, switch to LLM mode.

- **Time zones are server-local** unless you set `cron.timezone` in config.

- **Output longer than 4096 chars gets truncated** for Telegram. Design prompts to be concise or use `send_file` to deliver longer artifacts.

- **The cron notifier LLM is a separate cron from the data-collecting cron (2026-06-15, kanban pattern).** If you set up a data-collecting no-agent cron (e.g. `kanban-watcher-poll` writing to `watcher_state.json`) and a downstream LLM notifier cron (e.g. `kanban-completion-notifier` reading the same state file), they're TWO crons that have to be registered separately. The data-collecting cron runs `no-agent` (zero token cost); the notifier runs in LLM mode (token cost per run, but only when there's data to notify). Both should use `--deliver local` and write to `~/.hermes/cron/output/<job_id>/` for audit. **If you only register the LLM notifier, the data file stays empty; if you only register the data collector, the user never gets told.**

- **NEVER use an LLM-driven cron to format-and-send a notification. Use `no_agent` + `hermes send --to <platform>` (2026-06-15, Bug 8, the "[SILENT] antipattern").** The system note injected into every cron LLM says: *"do NOT use send_message or try to deliver the output yourself"*. If the prompt says `call send_message(telegram)`, the LLM obeys the system note and returns `[SILENT]`. **The cron reports `last_status: ok` because the LLM didn't crash — but 0 messages are sent.** Verified 2026-06-15: `kanban-completion-notifier` ran 1,988 times over 4 days, 1,988 `[SILENT]` responses, 0 user notifications, ~18M input tokens burned. **Fix:** make the notifier a `no_agent: true` script that calls `hermes send --to telegram <msg>` via subprocess. Pattern: read state file → if empty exit 0 → if items, format + send + clear state. **The "rule of fit":** a cron that "reads state, formats a message, and sends it" is mechanical — it should be a script, not an LLM. LLM-driven crons are for tasks that need reasoning (synthesis, format choice, content decisions). Watchdog notifiers fail the same way every time, so a deterministic script is strictly better. Reference implementation: `~/.hermes/scripts/kanban-notify.py` (paired with `kanban-watcher.py` as the data collector — see `devops:kanban-orchestrator` SKILL.md "The watcher + notifier is a TWO-script architecture").
