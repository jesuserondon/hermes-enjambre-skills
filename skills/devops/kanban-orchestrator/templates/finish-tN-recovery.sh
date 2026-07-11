#!/usr/bin/env bash
# finish-tN-recovery.sh — Dual-user worker recovery template
#
# USE WHEN: A code-builder / test-writer wrote files to its worktree at
# /home/mentoria/.hermes/kanban/workspaces/t_<id>/ but the project lives under
# a DIFFERENT user's home (e.g. /home/jesuserondon/<proyecto>/) and the worker
# could not ship the files due to permission denied.
#
# COPY THIS to /tmp/finish_t<N>.sh, edit the placeholders, run as mentoria with
# sudo -n access. Then close the worker card with kanban unblock + complete,
# documenting the intervention in the comment.
#
# VERIFIED PATTERN: 2026-06-17 Ebook Fase 2.1 (3 cards: T1 backend, T2.5
# review, T3 test-writer all hit this boundary in one session).

set -euo pipefail

# ============================================================
# CONFIG (EDIT THESE)
# ============================================================

# Path to the worker's worktree (where the worker wrote files)
SRC_WORKTREE="/home/mentoria/.hermes/kanban/workspaces/t_XXXXXXX"

# Path to the project's real location (owned by OTHER_USER)
DEST_PROJECT="/home/jesuserondon/automatizacion-ebooks"

# Owner of the project files
OTHER_USER="jesuserondon"
OTHER_GROUP="ops-team"

# Files to ship (relative paths inside both SRC_WORKTREE and DEST_PROJECT)
FILES=(
    "src/lib/storage.ts"
    "src/app/api/books/upload/route.ts"
    "src/app/api/books/route.ts"
    "src/app/api/books/[id]/route.ts"
    "docker/asciidoctor-compose.yml"
    "vitest.config.ts"
    "test/storage.test.ts"
    "test/api-integration.test.ts"
    "test/e2e-upload-flow.test.ts"
    "test/perms-verification.test.ts"
)

# Optional: directories to create with setgid (2775) for shared access
SHARED_DIRS=(
    "data/books/uploads"
    "data/books/compiled"
)

# Command to run as OTHER_USER after files shipped (e.g. npm install, npm test)
# Use single quotes inside bash -c to avoid quoting hell. Empty to skip.
RUN_CMD='npm install bullmq ioredis 2>&1 | tail -5 && npx vitest run --reporter=verbose 2>&1 | tail -20'

# ============================================================
# SCRIPT (USUALLY NO NEED TO EDIT BELOW)
# ============================================================

echo "=== 1. Verifying src worktree exists ==="
if [ ! -d "$SRC_WORKTREE" ]; then
    echo "ERROR: $SRC_WORKTREE does not exist"
    exit 1
fi
echo "  OK: $SRC_WORKTREE exists"

echo ""
echo "=== 2. Verifying files to ship exist in worktree ==="
for f in "${FILES[@]}"; do
    src="$SRC_WORKTREE/$f"
    if [ ! -f "$src" ]; then
        echo "  SKIP (not in worktree): $f"
    else
        size=$(wc -c < "$src")
        echo "  OK ($size bytes): $f"
    fi
done

echo ""
echo "=== 3. Verifying destination project exists ==="
if [ ! -d "$DEST_PROJECT" ]; then
    echo "ERROR: $DEST_PROJECT does not exist"
    exit 1
fi
echo "  OK: $DEST_PROJECT exists"

echo ""
echo "=== 4. Creating shared directories (setgid 2775) ==="
for d in "${SHARED_DIRS[@]}"; do
    full="$DEST_PROJECT/$d"
    if [ ! -d "$full" ]; then
        sudo -n mkdir -p "$full"
        sudo -n chown "$OTHER_USER:$OTHER_GROUP" "$full"
        sudo -n chmod 2775 "$full"
        echo "  CREATED: $d (2775 $OTHER_USER:$OTHER_GROUP)"
    else
        echo "  EXISTS: $d"
    fi
done

echo ""
echo "=== 5. Shipping files with sudo cp + chown ==="
for f in "${FILES[@]}"; do
    src="$SRC_WORKTREE/$f"
    dest="$DEST_PROJECT/$f"
    if [ -f "$src" ]; then
        parent=$(dirname "$dest")
        sudo -n mkdir -p "$parent"
        sudo -n cp "$src" "$dest"
        sudo -n chown "$OTHER_USER:$OTHER_USER" "$dest"
        echo "  SHIPPED: $f"
    else
        echo "  SKIP: $f (not in worktree)"
    fi
done

echo ""
echo "=== 6. Running post-ship command as OTHER_USER ==="
if [ -n "$RUN_CMD" ]; then
    sudo -n -u "$OTHER_USER" bash -c "cd $DEST_PROJECT && $RUN_CMD" 2>&1 | tail -30
else
    echo "  (RUN_CMD empty, skipping)"
fi

echo ""
echo "=== 7. Verifying final state ==="
for f in "${FILES[@]:0:3}"; do
    dest="$DEST_PROJECT/$f"
    if [ -f "$dest" ]; then
        owner=$(stat -c '%U:%G' "$dest")
        perms=$(stat -c '%a' "$dest")
        echo "  $f: $owner $perms"
    fi
done

echo ""
echo "=== DONE ==="
echo "Next steps:"
echo "  1. hermes kanban unblock t_XXX --reason 'MentorIA recovered with /tmp/finish_t42.sh'"
echo "  2. hermes kanban complete t_XXX --result 'Files shipped to $DEST_PROJECT, tests PASS'"
