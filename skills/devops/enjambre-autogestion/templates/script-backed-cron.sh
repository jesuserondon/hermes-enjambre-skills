#!/usr/bin/env bash
# Template: script-backed cron pattern (2026-06-23)
# Mata el bug [SILENT truncado: el script decide si notificar (exit 0/1),
# el agente LLM solo redacta cuando hay algo real que decir.
#
# Nivel: 0/1 (read-only + report)
# Reemplaza: cualquier cron LLM-driven que use deliver=telegram

set -u

# === CONFIGURAR AQUÍ ===
DB="$HOME/.hermes/kanban.db"  # o la fuente que vigiles
LOG="/tmp/handler-X.log"
NOW=$(date +%s)
IDEMPOTENCY_FILE="/tmp/handler-X-notified.json"

# === CHECK 1: ¿hay algo accionable? ===
SHOULD_NOTIFY=$(sqlite3 "$DB" "SELECT COUNT(*) FROM <tabla> WHERE <condición_principal>")
if [ "$SHOULD_NOTIFY" = "0" ]; then
  # Silencio total
  exit 1
fi

# === CHECK 2: circuit breaker 1/día (si aplica) ===
if [ -f "$IDEMPOTENCY_FILE" ]; then
  LAST=$(cat "$IDEMPOTENCY_FILE" | tr -d '[:space:]')
  if [ $((NOW - LAST)) -lt 86400 ]; then
    exit 1  # ya notificado hoy
  fi
fi

# === CHECK 3: filtros más finos (opcional) ===
DETAIL=$(sqlite3 "$DB" "SELECT id, <cols> FROM <tabla> WHERE <condición_principal>")
if [ -z "$DETAIL" ]; then
  exit 1
fi

# === OUTPUT para el agente LLM (si decides usar agente) o para entrega directa ===
echo "🚨 Acción requerida:"
echo "$DETAIL"

# Marcar como notificado (idempotencia)
echo "$NOW" > "$IDEMPOTENCY_FILE"
exit 0

# === RECETA DEL CRON ===
# Para crear el cron que use este script:
#
# hermes cron create "*/5 * * * *" --name enjambre-X \
#   --script ~/.hermes/handlers/on_X.sh \
#   --no-agent --deliver telegram
#
# Si quieres que el LLM redacte el mensaje final:
# - Quita --no-agent
# - Pasa --skills agent-discipline
# - El script exit 0 con stdout se inyecta como contexto al agente
