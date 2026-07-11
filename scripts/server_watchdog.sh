#!/bin/bash
# server_watchdog.sh - Monitor del Mac mini (MentorIA)
# Patron watchdog: stdout vacio = todo OK (silencio)
#                stdout con texto = alerta (se envia a Telegram)
#
# Checks: Docker daemon, servicios criticos (con health endpoints),
#         disco, memoria, n8n local/cloud, backups, gateway hermes
#
# ============================================================================
# DIRECTRIZ OPERATIVA: Cada vez que se agregue un Docker nuevo a este server,
# DEBE agregarse a la seccion CRITICAL_SERVICES de abajo.
# Esto es ley: si no esta aca, no se monitorea.
# ============================================================================

ALERTS=""

# ============================================================================
# CRITICAL_SERVICES - Lista maestra de servicios que DEBEN estar arriba
# ============================================================================
# Formato: "container_name|health_check_url"
# - Si el container no esta corriendo -> alerta
# - Si el container esta running pero el health_check_url falla -> alerta
# - Si no se especifica health_check_url, solo valida que este 'running'
# ============================================================================
CRITICAL_SERVICES=(
    # === n8n (automatizaciones) ===
    "n8n|http://${TMSVE_HOST:-192.168.1.108}:5678/healthz"

    # === Honcho (memoria persistente) ===
    "honcho-api|http://127.0.0.1:8001/health"
    "honcho-deriver|"
    "honcho-postgres|"
    "honcho-redis|"

    # === Infra critica del ecosistema ===
    "portainer|"          # gestion docker
    "cloudflared|"        # tunel externo
    "uptime-kuma|"        # monitor externo
    "homepage|"           # dashboard

    # === Servicios de soporte (puerto PUBLICO) ===
    "adguardhome|"
    "filebrowser|"

    # === Otros (NO alertes si caen, son opcionales) ===
    # plex, jdownloader, qbittorrent, metube, immich_*: si caen, no es critico
    # Anadirlos aca solo si se vuelven criticos para el usuario
)
# ============================================================================
# FIN CRITICAL_SERVICES - cualquier servicio nuevo va ACÁ
# ============================================================================

# 1. Validar cada servicio critico
if command -v docker &>/dev/null && docker info &>/dev/null; then
    for entry in "${CRITICAL_SERVICES[@]}"; do
        container="${entry%%|*}"
        health_url="${entry#*|}"

        # Estado del container
        STATE=$(docker inspect --format='{{.State.Status}}' "$container" 2>/dev/null)

        if [ -z "$STATE" ]; then
            ALERTS+="❌ CRÍTICO no existe: $container"$'\\n'
        elif [ "$STATE" != "running" ]; then
            # Si lleva >7d exited, probablemente intencional (igual alertar suavemente)
            EXITED_AT=$(docker inspect --format='{{.State.FinishedAt}}' "$container" 2>/dev/null | head -c 10)
            if [ -n "$EXITED_AT" ]; then
                EXIT_TS=$(date -d "$EXITED_AT" +%s 2>/dev/null)
                NOW_TS=$(date +%s)
                if [ -n "$EXIT_TS" ]; then
                    AGE_D=$(( (NOW_TS - EXIT_TS) / 86400 ))
                    if [ "$AGE_D" -le 7 ]; then
                        ALERTS+="🐳 $container CAÍDO (${AGE_D}d, estado: $STATE)"$'\\n'
                    else
                        # Caído >7d: probablemente intencional, alerta informativa
                        ALERTS+="ℹ️  $container caído hace ${AGE_D}d (intencional?)"$'\\n'
                    fi
                fi
            else
                ALERTS+="🐳 $container CAÍDO (estado: $STATE)"$'\\n'
            fi
        else
            # Container running -> validar health endpoint si existe
            if [ -n "$health_url" ]; then
                if ! curl -sf -m 5 "$health_url" >/dev/null 2>&1; then
                    ALERTS+="⚠️  $container running pero health FAIL: $health_url"$'\\n'
                fi
            fi
        fi
    done
fi

# 2. Docker daemon
if command -v docker &>/dev/null && ! docker info &>/dev/null; then
    ALERTS+="🐳 Docker daemon NO responde"$'\\n'
fi

# 3. Disco
DISK_PCT=$(df -h / 2>/dev/null | tail -1 | awk '{print $5}' | tr -d '%')
if [ -n "$DISK_PCT" ] && [ "$DISK_PCT" -gt 85 ]; then
    ALERTS+="💾 Disco al ${DISK_PCT}%"$'\\n'
fi

# 4. Memoria
MEM_PCT=$(free 2>/dev/null | awk '/Mem:/ {printf "%.0f", $3/$2*100}')
if [ -n "$MEM_PCT" ] && [ "$MEM_PCT" -gt 90 ]; then
    ALERTS+="🧠 RAM al ${MEM_PCT}%"$'\\n'
fi

# 5. n8n cloud (sanity check; 302 = Cloudflare OK)
if ! curl -sf -m 5 -o /dev/null https://n8n.tmsve.com/healthz; then
    CODE=$(curl -s -m 5 -o /dev/null -w "%{http_code}" https://n8n.tmsve.com/healthz 2>/dev/null)
    if [ "$CODE" != "302" ] && [ "$CODE" != "200" ]; then
        ALERTS+="☁️  n8n cloud HTTP ${CODE} (inesperado)"$'\\n'
    fi
fi

# 6. Ultimo backup (busca .zip que es el formato real)
LAST_BK=$(ls -t ~/backups/hermes-backup-*.zip 2>/dev/null | head -1)
if [ -z "$LAST_BK" ]; then
    # Si ~/backups/ esta vacio, busca en ~/
    LAST_BK=$(ls -t ~/hermes-backup-*.zip 2>/dev/null | head -1)
fi
if [ -z "$LAST_BK" ]; then
    ALERTS+="📦 No hay backups"$'\\n'
else
    AGE_DAYS=$(( ($(date +%s) - $(stat -c %Y "$LAST_BK")) / 86400 ))
    if [ "$AGE_DAYS" -gt 1 ]; then
        ALERTS+="📦 Último backup hace ${AGE_DAYS} días: $(basename $LAST_BK)"$'\\n'
    fi
fi

# 7. Hermes gateway vivo
if ! pgrep -f "hermes.*gateway" >/dev/null 2>&1; then
    ALERTS+="⚙️  Hermes gateway NO está corriendo"$'\\n'
fi

# ============================================================================
# Auto-reparaciones silenciosas (sin notificar a menos que fallen)
# ============================================================================

# Repara gateway si murio
if ! pgrep -f "hermes.*gateway" >/dev/null 2>&1; then
    hermes gateway start &>/dev/null
    sleep 2
    if pgrep -f "hermes.*gateway" >/dev/null 2>&1; then
        ALERTS+="⚙️  Gateway reiniciado automáticamente"$'\\n'
    else
        ALERTS+="⚙️  Gateway NO se pudo reiniciar (revisar manualmente)"$'\\n'
    fi
fi

# Repara Docker daemon si murio
if command -v docker &>/dev/null && ! docker info &>/dev/null; then
    systemctl start docker 2>/dev/null || service docker start 2>/dev/null
    sleep 3
    if docker info &>/dev/null; then
        ALERTS+="🐳 Docker daemon reiniciado automáticamente"$'\\n'
    fi
fi

# Repara Honcho (deriver) si cayo - es el unico que NO deberia auto-restart
# (el API y DB ya tienen restart=unless-stopped, pero por si acaso)
if command -v docker &>/dev/null && docker info &>/dev/null; then
    HONCHO_DERIVER_STATE=$(docker inspect --format='{{.State.Status}}' honcho-deriver 2>/dev/null)
    if [ "$HONCHO_DERIVER_STATE" != "running" ]; then
        cd ~/honcho-data && docker compose up -d deriver &>/dev/null
        sleep 2
        if [ "$(docker inspect --format='{{.State.Status}}' honcho-deriver 2>/dev/null)" = "running" ]; then
            ALERTS+="🧠 honcho-deriver reiniciado automáticamente"$'\\n'
        else
            ALERTS+="🧠 honcho-deriver NO se pudo reiniciar"$'\\n'
        fi
    fi
fi

# ============================================================================
# Salida final
# ============================================================================
if [ -n "$ALERTS" ]; then
    echo -e "🚨 *SERVIDOR — Alertas* ($(date '+%Y-%m-%d %H:%M'))\\n${ALERTS}"
fi
# (silencio si no hay alertas = patron watchdog)
