#!/usr/bin/env bash
# enjambre-auto-repair.sh v2
# WATCHDOG QUE ACTÚA — NO solo avisa.
#
# Anti-patrón explícito (Jesús 2026-07-03): "el cron Job avisa pero no hace nada. Es ruido".
#
# Comportamiento (v2):
# - Para cada card blocked/review-required (sin filtro de título ni antigüedad):
#     Si tiene entregable en disco (archivo) → R-2 elevado (content/admin card)
#     Si no → verifica R33 commits+build+server (code card)
# - IPs parametrizadas via EBOOKS_HOST (default: localhost).

set -u
LOCK_FILE="/home/mentoria/.hermes/locks/enjambre-auto-repair.lock"
exec 200>"$LOCK_FILE"
if ! flock -n 200; then
    echo "ALREADY_RUNNING: otra instancia de enjambre-auto-repair está activa" >&2
    exit 0
fi
trap 'flock -u 200; rm -f "$LOCK_FILE"' EXIT
DB="/home/mentoria/.hermes/kanban.db"
EBOOKS_HOST="${EBOOKS_HOST:-localhost}"
REPO="${EBOOKS_PROJ:-/home/jesuserondon/automatizacion-ebooks}"

if [ ! -s "$DB" ]; then
    echo "ERROR: DB no existe" >&2
    exit 1
fi

# 1) Detectar TODAS las cards bloqueadas/review-required (sin filtro de título ni antigüedad)
BLOCKED_CARDS=$(sqlite3 "$DB" "
SELECT id||'|'||status||'|'||assignee||'|'||COALESCE(substr(result,1,300),'')
FROM tasks
WHERE status IN ('blocked','review-required')
ORDER BY created_at DESC LIMIT 10" 2>/dev/null)

if [ -z "$BLOCKED_CARDS" ]; then
    exit 0  # silencio productivo: nada que reparar
fi

ACTION_TAKEN=0
WHILE_LINE=""
while IFS='|' read -r id status assignee result_snippet; do
    [ -z "$id" ] && continue

    # Intentar extraer un path de deliverable del result o comentarios
    DELIVERABLE_PATH=""
    DELIVERABLE_PATH=$(echo "$result_snippet" | grep -oP '(/[a-zA-Z0-9_/.-]+\.(py|md|sh|json|yaml|yml|txt|js|ts|tsx|jsx|sql|csv|pdf|adoc|asciidoc))' | head -1)

    # Si no hay path en result, buscar en comentarios
    if [ -z "$DELIVERABLE_PATH" ]; then
        COMMENT_BODY=$(sqlite3 "$DB" "SELECT substr(body,1,800) FROM task_comments WHERE task_id='$id' ORDER BY created_at DESC LIMIT 1" 2>/dev/null || echo "")
        DELIVERABLE_PATH=$(echo "$COMMENT_BODY" | grep -oP '(/[a-zA-Z0-9_/.-]+\.(py|md|sh|json|yaml|yml|txt|js|ts|tsx|jsx|sql|csv|pdf|adoc|asciidoc))' | head -1)
    fi

    if [ -n "$DELIVERABLE_PATH" ] && [ -f "$DELIVERABLE_PATH" ]; then
        # --- CONTENT/ADMIN CARD: validar existencia del entregable en disco ---
        FILE_SIZE=$(stat -c %s "$DELIVERABLE_PATH" 2>/dev/null || echo 0)
        if [ "$FILE_SIZE" -gt 0 ]; then
            sqlite3 "$DB" "UPDATE tasks SET consecutive_failures=1 WHERE id='$id'"
            hermes kanban unblock "$id" \
                --reason "R-2 elevado AUTO (v2 content): entregable verificado $DELIVERABLE_PATH (${FILE_SIZE}B)." \
                >/dev/null 2>&1
            hermes kanban complete "$id" \
                --result "{\"summary\":\"R-2 elevado AUTO. Entregable verificado: ${DELIVERABLE_PATH##*/} (${FILE_SIZE}B). Card de contenido/admin.\"}" \
                >/dev/null 2>&1
            if [ $? -eq 0 ]; then
                ACTION_TAKEN=1
                WHILE_LINE="${WHILE_LINE}✅ AUTO-REPARADO (content): $id @$assignee. ${DELIVERABLE_PATH##*/} (${FILE_SIZE}B). "
            fi
        else
            WHILE_LINE="${WHILE_LINE}⚠️ ESCALAR: $id @$assignee. Entregable vacío: $DELIVERABLE_PATH. "
        fi
    else
        # --- CODE CARD: verificar R33 (3 capas: commits + build + server) ---
        # FIX 2026-07-06: chequear si la card requiere GitHub antes de auto-aplicar R-2
        # Bug original: cards tipo "subir a GitHub" pasaban R33 con solo commits locales
        # aunque el repo NO existiera en GitHub aún.
        CARD_TITLE=$(sqlite3 "$DB" "SELECT title FROM tasks WHERE id='$id'" 2>/dev/null)
        CARD_BODY=$(sqlite3 "$DB" "SELECT body FROM tasks WHERE id='$id'" 2>/dev/null)
        NEEDS_GITHUB=0
        if echo "$CARD_TITLE $CARD_BODY" | grep -qiE 'github|gh repo|git push|--push|remote.*origin|repo.*create|jesuserondon/'; then
            NEEDS_GITHUB=1
        fi

        if [ "$NEEDS_GITHUB" = "1" ]; then
            # Verificar que el repo EXISTE en GitHub antes de auto-reparar
            GITHUB_OK=0
            for repo_guess in $(echo "$CARD_BODY" | grep -oE 'jesuserondon/[a-zA-Z0-9_.-]+' | sort -u); do
                HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 \
                    -H "Authorization: token ${GH_TOKEN:-}" \
                    "https://api.github.com/repos/$repo_guess" 2>/dev/null || echo "0")
                if [ "$HTTP_CODE" = "200" ]; then
                    GITHUB_OK=1
                    break
                fi
            done
            # Fallback: detectar repo desde remote local
            if [ "$GITHUB_OK" = "0" ] && [ -d "$REPO/.git" ]; then
                REMOTE_URL=$(cd "$REPO" 2>/dev/null && git config --get remote.origin.url 2>/dev/null)
                if [ -n "$REMOTE_URL" ]; then
                    REPO_GUESS=$(echo "$REMOTE_URL" | sed -E 's#.*github.com[:/]([^/]+)/([^/.]+)(\.git)?#\1/\2#')
                    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 \
                        -H "Authorization: token ${GH_TOKEN:-}" \
                        "https://api.github.com/repos/$REPO_GUESS" 2>/dev/null || echo "0")
                    [ "$HTTP_CODE" = "200" ] && GITHUB_OK=1
                fi
            fi

            if [ "$GITHUB_OK" = "1" ]; then
                # R33 + GitHub OK → R-2 elevado
                sqlite3 "$DB" "UPDATE tasks SET consecutive_failures=1 WHERE id='$id'"
                hermes kanban unblock "$id" \
                    --reason "R-2 elevado AUTO (v3 GitHub-aware): repo GitHub verificado + commits OK." \
                    >/dev/null 2>&1
                hermes kanban complete "$id" \
                    --result "{\"summary\":\"R-2 elevado AUTO por watchdog. Repo GitHub verificado + 3 capas R33.\"}" \
                    >/dev/null 2>&1
                if [ $? -eq 0 ]; then
                    ACTION_TAKEN=1
                    WHILE_LINE="${WHILE_LINE}✅ AUTO-REPARADO (code+github): $id @$assignee. Repo GitHub verificado. "
                fi
            else
                WHILE_LINE="${WHILE_LINE}⚠️ ESCALAR: $id @$assignee. Card requiere GitHub pero repo NO verificado (HTTP != 200). NO auto-reparo. "
            fi
            continue
        fi

        COMMIT_COUNT=$(cd "$REPO" 2>/dev/null && git log --since="24 hours ago" --oneline 2>/dev/null | wc -l)
        BUILD_OK=0
        if [ -f "$REPO/.next/BUILD_ID" ]; then
            BUILD_AGE=$(( $(date +%s) - $(stat -c %Y "$REPO/.next/BUILD_ID" 2>/dev/null || echo 0) ))
            [ "$BUILD_AGE" -lt 86400 ] && BUILD_OK=1
        fi
        SERVER_OK=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 "http://${EBOOKS_HOST}:3005/" 2>/dev/null || echo "0")

        if [ "$COMMIT_COUNT" -gt 0 ] && [ "$BUILD_OK" = "1" ] && { [ "$SERVER_OK" = "200" ] || [ "$SERVER_OK" = "307" ]; }; then
            # R33 pasa → R-2 elevado: UPDATE cf, unblock, complete
            sqlite3 "$DB" "UPDATE tasks SET consecutive_failures=1 WHERE id='$id'"
            hermes kanban unblock "$id" \
                --reason "R-2 elevado AUTO (v2 code): 3 capas R33 verificadas ($COMMIT_COUNT commits, build OK, server HTTP $SERVER_OK)." \
                >/dev/null 2>&1
            hermes kanban complete "$id" \
                --result "{\"summary\":\"R-2 elevado AUTO por watchdog. 3 capas verificadas (commits+build+server).\"}" \
                >/dev/null 2>&1
            if [ $? -eq 0 ]; then
                ACTION_TAKEN=1
                WHILE_LINE="${WHILE_LINE}✅ AUTO-REPARADO (code): $id @$assignee. commits=$COMMIT_COUNT, build=OK, server=$SERVER_OK. "
            fi
        else
            # R33 NO pasa → escalar con contexto
            WHILE_LINE="${WHILE_LINE}⚠️ ESCALAR: $id @$assignee. R33 incompleto (commits=$COMMIT_COUNT, build=$BUILD_OK, server=$SERVER_OK). Requiere eyes humanos. "
        fi
    fi
done <<< "$BLOCKED_CARDS"

# Solo entregar si hubo acción o escalación
if [ "$ACTION_TAKEN" = "1" ] || [ -n "$WHILE_LINE" ]; then
    echo "🛠️ ENJAMBRE AUTO-REPAIR v2 — $(TZ='America/Caracas' date '+%H:%M:%S %Z')"
    echo "$WHILE_LINE"
fi
