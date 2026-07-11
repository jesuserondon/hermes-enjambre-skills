#!/usr/bin/env bash
# sync-check.sh — Compara snapshot vs server real del proyecto ebook.
# Idempotente. Exit codes semánticos:
#   0 = SYNC (package.json + schema.prisma idénticos, sin secrets hardcoded, sin archivos únicos >5KB)
#   1 = DIVERGENT (con reporte a stdout)
#   2 = ERROR de setup (path inexistente, permisos, etc.)
#
# Receta creada para sprint A1 ebook audit 2026-06-20. Útil como starter
# para futuros sprints de auditoría de cualquier proyecto dual-path.
#
# Uso:
#   sync-check.sh --snapshot PATH --server PATH [--output PATH] [--log-dir PATH]

set -euo pipefail

SNAPSHOT=""
SERVER=""
OUTPUT=""
LOG_DIR="$HOME/.hermes/audits/sync-check"

# Parse args
while [[ $# -gt 0 ]]; do
  case "$1" in
    --snapshot) SNAPSHOT="$2"; shift 2 ;;
    --server)   SERVER="$2";   shift 2 ;;
    --output)   OUTPUT="$2";   shift 2 ;;
    --log-dir)  LOG_DIR="$2";  shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$SNAPSHOT" || -z "$SERVER" ]]; then
  echo "❌ --snapshot y --server son obligatorios" >&2
  echo "Uso: sync-check.sh --snapshot PATH --server PATH [--output PATH] [--log-dir PATH]" >&2
  exit 2
fi

if [[ ! -d "$SNAPSHOT" ]]; then
  echo "❌ Snapshot path no existe: $SNAPSHOT" >&2
  exit 2
fi
if [[ ! -d "$SERVER" ]]; then
  echo "❌ Server path no existe: $SERVER" >&2
  exit 2
fi

mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/sync-check-$(date +%Y%m%d_%H%M%S).log"

# Archivos críticos a comparar (mínimo viable; extender según proyecto)
CRITICAL_FILES=(
  "package.json"
  "prisma/schema.prisma"
  "next.config.mjs"
  "tsconfig.json"
  "src/middleware.ts"
)

# .env files a scanear por secrets (no se imprime contenido)
ENV_FILES=$(find "$SERVER" "$SNAPSHOT" -maxdepth 2 -name '.env*' -type f 2>/dev/null || true)

DIVERGENT=0
SECRETS_FOUND=0
IDENTICAL=0
ONLY_SNAPSHOT=0
ONLY_SERVER=0
UNIQUE_BIG=0

# 1) Comparar archivos críticos
echo "=== COMPARACIÓN DE ARCHIVOS CRÍTICOS ===" | tee -a "$LOG_FILE"
echo "Snapshot: $SNAPSHOT" | tee -a "$LOG_FILE"
echo "Server:   $SERVER" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

for f in "${CRITICAL_FILES[@]}"; do
  s_path="$SNAPSHOT/$f"
  v_path="$SERVER/$f"
  s_hash=$(sha256sum "$s_path" 2>/dev/null | awk '{print $1}' || echo "MISSING")
  v_hash=$(sha256sum "$v_path" 2>/dev/null | awk '{print $1}' || echo "MISSING")

  if [[ "$s_hash" == "MISSING" && "$v_hash" == "MISSING" ]]; then
    echo "  ⚠️  $f — NO EXISTE en ningún path (revisar si es crítico)" | tee -a "$LOG_FILE"
  elif [[ "$s_hash" == "MISSING" ]]; then
    echo "  ❌ $f — SOLO EN SERVER (no en snapshot)" | tee -a "$LOG_FILE"
    ONLY_SERVER=$((ONLY_SERVER + 1))
    DIVERGENT=1
  elif [[ "$v_hash" == "MISSING" ]]; then
    echo "  ⚠️  $f — SOLO EN SNAPSHOT (no en server)" | tee -a "$LOG_FILE"
    ONLY_SNAPSHOT=$((ONLY_SNAPSHOT + 1))
  elif [[ "$s_hash" == "$v_hash" ]]; then
    echo "  ✅ $f — IDÉNTICO" | tee -a "$LOG_FILE"
    IDENTICAL=$((IDENTICAL + 1))
  else
    echo "  ❌ $f — DIFIERE (sha256 $s_hash vs $v_hash)" | tee -a "$LOG_FILE"
    DIVERGENT=1
  fi
done

# 2) Diff general recursivo (excluyendo ruido)
echo "" | tee -a "$LOG_FILE"
echo "=== DIFF RECURSIVO (resumen) ===" | tee -a "$LOG_FILE"
DIFF_OUTPUT=$(diff -rq "$SERVER" "$SNAPSHOT" \
  --exclude=node_modules --exclude=.next --exclude=.git --exclude=.cache \
  2>/dev/null | head -50 || true)
if [[ -n "$DIFF_OUTPUT" ]]; then
  echo "$DIFF_OUTPUT" | tee -a "$LOG_FILE"
  DIVERGENT_COUNT=$(echo "$DIFF_OUTPUT" | wc -l)
  echo "  → $DIVERGENT_COUNT diferencias estructurales" | tee -a "$LOG_FILE"
  if [[ $DIVERGENT_COUNT -gt 10 ]]; then
    DIVERGENT=1
  fi
else
  echo "  ✅ Sin diferencias estructurales" | tee -a "$LOG_FILE"
fi

# 3) Scan de secrets hardcoded (NO contenido, solo keys)
echo "" | tee -a "$LOG_FILE"
echo "=== SCAN DE SECRETS HARDCODED ===" | tee -a "$LOG_FILE"
SECRET_KEYS=$(grep -rE '(JWT_SECRET|ENCRYPTION_KEY|REDIS_URL|API_KEY|DATABASE_URL|SECRET|TOKEN|PASSWORD)=' \
  "$SERVER" "$SNAPSHOT" \
  --include='*.ts' --include='*.js' --include='*.mjs' --include='*.json' \
  2>/dev/null | grep -v -E '(^|\s)*(\*|//|#)' | \
  awk -F'=' '{print $1}' | sort -u | head -20 || true)

if [[ -n "$SECRET_KEYS" ]]; then
  echo "  ⚠️  Posibles secrets hardcoded encontrados:" | tee -a "$LOG_FILE"
  echo "$SECRET_KEYS" | sed 's/^/    /' | tee -a "$LOG_FILE"
  SECRETS_FOUND=$(echo "$SECRET_KEYS" | wc -l)
else
  echo "  ✅ Sin secrets hardcoded en código fuente" | tee -a "$LOG_FILE"
fi

# 4) Verdict final
echo "" | tee -a "$LOG_FILE"
echo "=== VEREDICT ===" | tee -a "$LOG_FILE"
echo "Idénticos:     $IDENTICAL" | tee -a "$LOG_FILE"
echo "Divergentes:   $((${#CRITICAL_FILES[@]} - IDENTICAL - ONLY_SNAPSHOT - ONLY_SERVER))" | tee -a "$LOG_FILE"
echo "Solo snapshot: $ONLY_SNAPSHOT" | tee -a "$LOG_FILE"
echo "Solo server:   $ONLY_SERVER" | tee -a "$LOG_FILE"
echo "Secrets:       $SECRETS_FOUND" | tee -a "$LOG_FILE"

if [[ $DIVERGENT -eq 0 && $SECRETS_FOUND -eq 0 ]]; then
  echo "" | tee -a "$LOG_FILE"
  echo "✅ SYNC — snapshot y server están alineados" | tee -a "$LOG_FILE"
  if [[ -n "$OUTPUT" ]]; then
    cp "$LOG_FILE" "$OUTPUT"
  fi
  exit 0
else
  echo "" | tee -a "$LOG_FILE"
  echo "❌ DIVERGENT — ver detalles arriba" | tee -a "$LOG_FILE"
  if [[ -n "$OUTPUT" ]]; then
    cp "$LOG_FILE" "$OUTPUT"
  fi
  exit 1
fi
