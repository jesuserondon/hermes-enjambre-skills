#!/bin/bash
# Server watchdog — run via `hermes cron create --script ... --no-agent`
# Emits stdout ONLY when something is wrong. Empty output = silent = OK.
#
# ─────────────────────────────────────────────────────────────────────
# OPERATIONAL RULE: every Docker container on this host MUST be
# registered in CRITICAL_SERVICES below, with its health endpoint
# (or an empty string if it has none). If a container is not listed,
# it will NOT be monitored and silent failures are possible.
#
# To register a new service: add one line to the CRITICAL_SERVICES
# array, then run `bash -n scripts/server_watchdog.sh` to validate.
# See references/critical-services-watchdog.md for the full procedure.
# ─────────────────────────────────────────────────────────────────────

set -u
ALERTS=""

# ── CRITICAL_SERVICES (the source of truth for what we monitor) ─────
# Format per entry: "container_name|health_url"
#   - If the container is not "running" -> alert
#   - If health_url is set and curl fails -> alert (even if running)
#   - Containers down > 7 days are flagged as "intentional?" not as
#     active alerts, to avoid noise from operator-stopped services.
# ─────────────────────────────────────────────────────────────────────
CRITICAL_SERVICES=(
    # === n8n (workflows + automations) ===
    "n8n|http://192.168.1.108:5678/healthz"

    # === Honcho (persistent cross-session memory) ===
    "honcho-api|http://127.0.0.1:8001/health"
    "honcho-deriver|"
    "honcho-postgres|"
    "honcho-redis|"

    # === Infrastructure (gateway, dashboards, DNS) ===
    "portainer|"
    "cloudflared|"
    "uptime-kuma|"
    "homepage|"
    "adguardhome|"
    "filebrowser|"

    # === Add new critical containers here ===
    # Example: "my-new-service|http://127.0.0.1:9000/health"
)
# ─────────────────────────────────────────────────────────────────────

# ── 1. Validate every critical service ─────────────────────────────
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    for entry in "${CRITICAL_SERVICES[@]}"; do
        container="${entry%%|*}"
        health_url="${entry#*|}"

        STATE=$(docker inspect --format='{{.State.Status}}' "$container" 2>/dev/null)

        if [ -z "$STATE" ]; then
            ALERTS+="❌ *CRÍTICO no existe:* $container\n"
        elif [ "$STATE" != "running" ]; then
            # Detect "down for >7d" = likely intentional
            EXITED_AT=$(docker inspect --format='{{.State.FinishedAt}}' "$container" 2>/dev/null | head -c 10)
            if [ -n "$EXITED_AT" ]; then
                EXIT_TS=$(date -d "$EXITED_AT" +%s 2>/dev/null)
                NOW_TS=$(date +%s)
                if [ -n "$EXIT_TS" ]; then
                    AGE_D=$(( (NOW_TS - EXIT_TS) / 86400 ))
                    if [ "$AGE_D" -le 7 ]; then
                        ALERTS+="🐳 *$container CAÍDO* (${AGE_D}d, estado: $STATE)\n"
                    else
                        ALERTS+="ℹ️  *$container* caído hace ${AGE_D}d (intencional?)\n"
                    fi
                fi
            else
                ALERTS+="🐳 *$container CAÍDO* (estado: $STATE)\n"
            fi
        else
            # Container is running. If it exposes a health URL, check it.
            if [ -n "$health_url" ]; then
                if ! curl -sf -m 5 "$health_url" >/dev/null 2>&1; then
                    ALERTS+="⚠️  *$container* running pero health FAIL: $health_url\n"
                fi
            fi
        fi
    done
fi

# ── 2. Docker daemon itself ───────────────────────────────────────
if command -v docker >/dev/null 2>&1 && ! docker info >/dev/null 2>&1; then
    ALERTS+="🐳 *Docker daemon NO responde*\n"
fi

# ── 3. Disk usage on / ─────────────────────────────────────────────
DISK_PCT=$(df -h / 2>/dev/null | tail -1 | awk '{print $5}' | tr -d '%')
if [ -n "$DISK_PCT" ] && [ "$DISK_PCT" -gt 85 ] 2>/dev/null; then
    ALERTS+="💾 *Disco al ${DISK_PCT}%*\n"
fi

# ── 4. Memory pressure ─────────────────────────────────────────────
MEM_PCT=$(free 2>/dev/null | awk '/^Mem:/ {printf "%.0f", $3/$2*100}')
if [ -n "$MEM_PCT" ] && [ "$MEM_PCT" -gt 90 ] 2>/dev/null; then
    ALERTS+="🧠 *Memoria al ${MEM_PCT}%*\n"
fi

# ── 5. n8n local health (kept for redundancy with CRITICAL_SERVICES) ─
if ! curl -sf -m 5 http://192.168.1.108:5678/healthz >/dev/null 2>&1; then
    ALERTS+="🔧 *n8n local NO responde* (192.168.1.108:5678)\n"
fi

# ── 6. n8n cloud (302 = Cloudflare, OK) ────────────────────────────
if ! curl -sf -m 5 -o /dev/null https://n8n.tmsve.com/healthz; then
    CODE=$(curl -s -m 5 -o /dev/null -w "%{http_code}" https://n8n.tmsve.com/healthz 2>/dev/null)
    if [ "$CODE" != "302" ] && [ "$CODE" != "200" ]; then
        ALERTS+="☁️  *n8n cloud HTTP ${CODE}* (inesperado)\n"
    fi
fi

# ── 7. Backup freshness (Hermes backups are .zip, not .tar.gz) ────
BACKUP_DIR="$HOME/backups"
LAST_BK=""
if [ -d "$BACKUP_DIR" ]; then
    LAST_BK=$(find "$BACKUP_DIR" -maxdepth 2 -name "hermes-backup-*.zip" -printf "%T@\n" 2>/dev/null | sort -rn | head -1)
fi
if [ -z "$LAST_BK" ] && [ -d "$HOME" ]; then
    # Fallback: ~/hermes-backup-*.zip (in case cron ran but file not moved)
    LAST_BK=$(find "$HOME" -maxdepth 1 -name "hermes-backup-*.zip" -printf "%T@\n" 2>/dev/null | sort -rn | head -1)
fi
if [ -z "$LAST_BK" ]; then
    ALERTS+="📦 *No hay backups de Hermes*\n"
else
    # LAST_BK is a timestamp (seconds). Compute age.
    AGE_DAYS=$(( ($(date +%s) - ${LAST_BK%.*}) / 86400 ))
    if [ "$AGE_DAYS" -gt 1 ]; then
        ALERTS+="📦 *Último backup hace ${AGE_DAYS} días*\n"
    fi
fi

# ── 8. Hermes gateway status ───────────────────────────────────────
if ! pgrep -f "hermes.*gateway" >/dev/null 2>&1; then
    ALERTS+="⚕ *Hermes gateway NO está corriendo*\n"
fi

# ── Auto-repair (silent unless it fails) ───────────────────────────
# Gateway
if ! pgrep -f "hermes.*gateway" >/dev/null 2>&1; then
    hermes gateway start &>/dev/null
    sleep 2
    pgrep -f "hermes.*gateway" >/dev/null 2>&1 \
        && ALERTS+="⚙️  *Gateway reiniciado automáticamente*\n" \
        || ALERTS+="⚙️  *Gateway NO se pudo reiniciar*\n"
fi

# Docker daemon
if command -v docker >/dev/null 2>&1 && ! docker info >/dev/null 2>&1; then
    systemctl start docker 2>/dev/null || service docker start 2>/dev/null
    sleep 3
    docker info >/dev/null 2>&1 && ALERTS+="🐳 *Docker daemon reiniciado automáticamente*\n"
fi

# Honcho deriver (the only compose-managed service we auto-restart)
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    HD_STATE=$(docker inspect --format='{{.State.Status}}' honcho-deriver 2>/dev/null)
    if [ "$HD_STATE" != "running" ]; then
        if [ -f "$HOME/honcho-data/docker-compose.yml" ]; then
            (cd "$HOME/honcho-data" && docker compose up -d deriver &>/dev/null)
            sleep 2
            [ "$(docker inspect --format='{{.State.Status}}' honcho-deriver 2>/dev/null)" = "running" ] \
                && ALERTS+="🧠 *honcho-deriver reiniciado automáticamente*\n" \
                || ALERTS+="🧠 *honcho-deriver NO se pudo reiniciar*\n"
        fi
    fi
fi

# ── Emit only if there are alerts ──────────────────────────────────
if [ -n "$ALERTS" ]; then
    printf "🚨 *ALERTAS SERVIDOR* — %s\n%s" "$(date '+%Y-%m-%d %H:%M')" "$ALERTS"
fi
# Empty stdout = no delivery = all good.
