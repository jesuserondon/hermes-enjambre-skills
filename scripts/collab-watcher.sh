#!/bin/bash
# Watcher: notifica a MentorIA por Telegram cuando COLLAB_ANTIGRAVITY_MENTORIA.md cambia
FILE="/home/mentoria/workspace/Proyecto Ebook/COLLAB_ANTIGRAVITY_MENTORIA.md"
STATE="/home/mentoria/.hermes/kanban/collab_watcher_state.json"
mkdir -p "$(dirname "$STATE")"

LAST_SIZE=$(stat -c%s "$FILE" 2>/dev/null || echo 0)
PREV_SIZE=$(jq -r '.last_size // 0' "$STATE" 2>/dev/null || echo 0)

if [ "$LAST_SIZE" -le "$PREV_SIZE" ]; then
  exit 0  # sin cambios
fi

# Hay cambios nuevos. Extraer el último bloque añadido para mostrar contexto.
# Saco las últimas 30 líneas para que el contexto sea útil.
TAIL=$(tail -c 4000 "$FILE" 2>/dev/null)

# Persistir nuevo estado
cat > "$STATE" <<JSON
{"last_size": $LAST_SIZE, "last_check": "$(date -Iseconds)"}
JSON

# Mandar a Telegram vía hermes send
MSG="🔔 *Bitácora Ebook actualizada* ($(date '+%H:%M') -04:00)
Tamaño: $PREV_SIZE → $LAST_SIZE bytes

Últimas líneas del archivo:
\`\`\`
$(echo "$TAIL" | tail -30)
\`\`\`"

export PATH="/home/mentoria/.local/bin:$PATH"
hermes send --to telegram "$MSG" -q 2>&1 | tail -5 || echo "WARN: hermes send falló"

exit 0
