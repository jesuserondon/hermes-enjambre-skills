# File-Collab Watcher Template

Two scripts, two crons, no LLM. Copy these and change the file path.

## Script A — Watcher (detects changes to the COLLAB log)

Save as `~/.hermes/scripts/collab-watcher.sh`:

```bash
#!/bin/bash
# Watcher: notifica a MentorIA por Telegram cuando COLLAB_*.md cambia
FILE="/home/mentoria/workspace/<PROJECT_FOLDER>/<COLLAB_FILENAME>.md"
STATE="/home/mentoria/.hermes/kanban/collab_watcher_state.json"
mkdir -p "$(dirname "$STATE")"

LAST_SIZE=$(stat -c%s "$FILE" 2>/dev/null || echo 0)
PREV_SIZE=$(jq -r '.last_size // 0' "$STATE" 2>/dev/null || echo 0)

if [ "$LAST_SIZE" -le "$PREV_SIZE" ]; then
  exit 0  # sin cambios nuevos desde el último tick
fi

# Hay cambios nuevos. Extraer las últimas 30 líneas para contexto.
TAIL=$(tail -c 4000 "$FILE" 2>/dev/null)

# Persistir nuevo estado
cat > "$STATE" <<JSON
{"last_size": $LAST_SIZE, "last_check": "$(date -Iseconds)"}
JSON

# Mandar a Telegram vía hermes send
MSG="🔔 *Bitácora <PROJECT> actualizada* ($(date '+%H:%M') -04:00)
Tamaño: $PREV_SIZE → $LAST_SIZE bytes

Últimas líneas del archivo:
\`\`\`
$(echo "$TAIL" | tail -30)
\`\`\`"

# PATHS QUIRK: ~/.local/bin no está en el PATH del cron shell.
export PATH="/home/mentoria/.local/bin:$PATH"
# CLI QUIRK: el flag es --to, NO --target, NO --message.
hermes send --to telegram "$MSG" -q 2>&1 | tail -5 || echo "WARN: hermes send falló"

exit 0
```

Make it executable: `chmod +x ~/.hermes/scripts/collab-watcher.sh`

## Cron registration

```bash
hermes cron create 'every 2m' --name <project>-collab-watcher \
  --script collab-watcher.sh --no-agent --deliver local
```

`--no-agent` is mandatory: the script is pure mechanical, no LLM needed.
`--deliver local` is mandatory: stdout is NOT what the user wants; the script
already sends to Telegram itself.

## E2E test recipe (do this BEFORE trusting the cron)

```bash
# 1. Touch the file to simulate a peer write
echo "" >> "/path/to/COLLAB_*.md"

# 2. Run the script exactly as cron would (no TTY, no args)
bash /home/mentoria/.hermes/scripts/collab-watcher.sh
echo "exit: $?"

# 3. Verify state advanced
cat /home/mentoria/.hermes/kanban/collab_watcher_state.json

# 4. Verify Telegram received the message (check the user's chat history)
```

If exit != 0, the script has a bug. If exit = 0 but Telegram is silent,
`hermes send --to` is failing — run it manually with stderr visible.

## Why NO LLM in this cron

See `kanban-orchestrator` skill section "the watcher + notifier is a TWO-script
architecture" for the full rationale. TL;DR: a `no_agent: true` cron that runs
a script is cheap (0 tokens) and reliable (deterministic). An LLM-driven cron
for the same task would burn ~9K tokens per tick and risk the `[SILENT]`
failure mode where the LLM obeys the system note "do NOT use send_message".

## Per-project files (state isolation)

If you have multiple COLLAB logs (one per project), give each its own:
- Script: `collab-watcher-<project>.sh` with a different `FILE` and `STATE` path
- Cron: `--name <project>-collab-watcher` with a different `--script`
- State file: `collab_watcher_state_<project>.json`

This prevents one project's writes from polluting another's pending queue.
