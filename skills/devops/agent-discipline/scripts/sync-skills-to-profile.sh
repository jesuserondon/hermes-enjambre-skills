#!/usr/bin/env bash
# sync-skills-to-profile.sh — Sincroniza skills custom a un profile destino (R37)
#
# Uso:
#   ./sync-skills-to-profile.sh --assignee <name> --skills <csv> [--category devops]
#   ./sync-skills-to-profile.sh --assignee <name> --all
#
# Ejemplos:
#   ./sync-skills-to-profile.sh --assignee strategist --skills "multi-phase-orchestrator,agent-discipline,kanban-orchestrator"
#   ./sync-skills-to-profile.sh --assignee strategist --all
#
# Exit codes:
#   0 = OK (todas las skills sincronizadas o ya presentes)
#   1 = error de argumentos
#   2 = error de sync (skill no existe en source)
#   3 = preflight failed

set -euo pipefail

ASSIGNEE=""
SKILLS_CSV=""
CATEGORY="devops"
ALL=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --assignee) ASSIGNEE="$2"; shift 2 ;;
    --skills) SKILLS_CSV="$2"; shift 2 ;;
    --category) CATEGORY="$2"; shift 2 ;;
    --all) ALL=true; shift ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *) echo "ERROR: unknown flag $1" >&2; exit 1 ;;
  esac
done

if [[ -z "$ASSIGNEE" ]]; then
  echo "ERROR: --assignee required" >&2
  exit 1
fi

PROFILE_DIR="$HOME/.hermes/profiles/$ASSIGNEE/skills/$CATEGORY"
SOURCE_DIR="$HOME/.hermes/skills/$CATEGORY"

if [[ ! -d "$PROFILE_DIR" ]]; then
  echo "Creating profile skills dir: $PROFILE_DIR"
  mkdir -p "$PROFILE_DIR"
fi

# Recolectar skills a sincronizar
if [[ "$ALL" == "true" ]]; then
  if [[ ! -d "$SOURCE_DIR" ]]; then
    echo "ERROR: source dir not found: $SOURCE_DIR" >&2
    exit 2
  fi
  SKILLS=($(ls "$SOURCE_DIR"))
else
  if [[ -z "$SKILLS_CSV" ]]; then
    echo "ERROR: --skills or --all required" >&2
    exit 1
  fi
  IFS=',' read -ra SKILLS <<< "$SKILLS_CSV"
fi

# Sincronizar
SYNCED=()
SKIPPED=()
FAILED=()

for SKILL in "${SKILLS[@]}"; do
  TARGET="$PROFILE_DIR/$SKILL"
  SOURCE="$SOURCE_DIR/$SKILL"

  if [[ -d "$TARGET" ]]; then
    SKIPPED+=("$SKILL (already present)")
    continue
  fi

  if [[ ! -d "$SOURCE" ]]; then
    FAILED+=("$SKILL (not found in $SOURCE_DIR)")
    continue
  fi

  cp -r "$SOURCE" "$PROFILE_DIR/"
  SYNCED+=("$SKILL")
done

# Reporte
echo "=== Skill Sync Report (R37) ==="
echo "Profile:  $ASSIGNEE"
echo "Category: $CATEGORY"
echo ""

if [[ ${#SYNCED[@]} -gt 0 ]]; then
  echo "✅ Synced (${#SYNCED[@]}):"
  for S in "${SYNCED[@]}"; do
    echo "  + $S"
  done
fi

if [[ ${#SKIPPED[@]} -gt 0 ]]; then
  echo "⏭ Skipped (${#SKIPPED[@]}):"
  for S in "${SKIPPED[@]}"; do
    echo "  = $S"
  done
fi

if [[ ${#FAILED[@]} -gt 0 ]]; then
  echo "❌ Failed (${#FAILED[@]}):"
  for S in "${FAILED[@]}"; do
    echo "  - $S"
  done
  echo ""
  echo "ERROR: ${#FAILED[@]} skill(s) not found in source" >&2
  exit 2
fi

echo ""
echo "Total: ${#SYNCED[@]} synced, ${#SKIPPED[@]} skipped, ${#FAILED[@]} failed"
echo ""

# Preflight check si está disponible
PREFLIGHT="$HOME/.hermes/bin/kanban-preflight.py"
if [[ -f "$PREFLIGHT" && ${#SYNCED[@]} -gt 0 ]]; then
  echo "=== Preflight Check ==="
  ALL_SKILLS_CSV=$(IFS=,; echo "${SKILLS[*]}")
  if "$PREFLIGHT" --assignee "$ASSIGNEE" --skill "$ALL_SKILLS_CSV" --strict; then
    echo "✅ Preflight OK"
  else
    echo "⚠️ Preflight failed — revisar skills"
    exit 3
  fi
fi

exit 0
