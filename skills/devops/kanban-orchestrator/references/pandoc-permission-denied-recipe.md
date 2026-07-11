# Pandoc permission-denied diagnostic — when Pandoc fails writing `.adoc` in a per-book dir

**When:** a project uses Pandoc as a worker (e.g., Ebook conversion worker at `scripts/start-conversion-worker.ts`), the worker writes `.adoc` files into per-book subdirectories of `data/books/uploads/<bookId>/`, and Pandoc fails with `withFile: permission denied (Permission denied)`.

## Root cause (verified 2026-06-17, Ebook Fase 2.2)

The code creates the per-book directory with `mkdir(dirPath, { recursive: true, mode: 0o2775 })`. The setgid bit propagates the group (`ops-team`), but the **group-write bit (`g+w`) does NOT propagate from the parent directory**. The parent's `2775` mode is `rwxrwsr-x`, but new subdirectories created inside inherit `0755` (setgid preserves group membership, but not the mode bits).

Result: `drwxrwsr-x` parent → `drwxr-sr-x` new subdir (gid 1002 inherited, but only `r-x` for group). Workers in group `ops-team` can READ but not WRITE.

`setfacl -d -m g::rwx` (default ACL) WOULD fix this so future mkdirs inherit `g+w`, but **`setfacl` is NOT installed by default on Ubuntu noble** (libacl1 is installed but `acl` package is not). Fallback: explicit `chmod -R g+w` and `chmod 2775` after the fact, which is what the orchestrator did in this session.

## Diagnostic recipe

```bash
# 1. Confirm the parent has 2775
stat <project>/data/books/uploads/ | grep Access
# Expected: drwxrwsr-x  jesuserondon ops-team

# 2. Check the per-book subdir
stat <project>/data/books/uploads/<bookId>/ | grep Access
# If shows drwxr-sr-x (without 'w' in group), that's the bug.

# 3. Test write as the worker user
sudo -n -u mentoria bash -c "touch <project>/data/books/uploads/<bookId>/test_write"
# If "Permission denied", confirmed.

# 4. Check the worker log for the exact Pandoc error
tail -10 /tmp/worker_stderr.log
# Look for: "pandoc: <path>/content.adoc: withFile: permission denied (Permission denied)"
```

## Fix recipe (immediate, Nivel 0/1)

```bash
# Set group-write on all existing upload subdirs (recursive)
sudo -n chmod -R g+w <project>/data/books/uploads/

# Ensure setgid+group-write on dirs specifically
sudo -n find <project>/data/books/uploads/ -type d -exec chmod 2775 {} \;

# Verify
sudo -n -u mentoria bash -c "touch <project>/data/books/uploads/<bookId>/test_write && rm <project>/data/books/uploads/<bookId>/test_write"
# Expected: WRITE OK
```

## Permanent fix (delegate to enjambre)

Create a HOTFIX card for code-builder:

> Modify `src/lib/storage.ts` so that after every `mkdir(dirPath, { recursive: true, mode: 0o2775 })`, the code runs `await chmod(dirPath, 0o2775)` to force the bits regardless of parent mode. **Recursive mkdir mode is unreliable across umasks; explicit chmod after the fact is the durable pattern.**

OR: install `setfacl` via `apt install -y acl` and add `setfacl -d -m g::rwx <project>/data/books/uploads/` once. Both work; the chmod-explicit approach is filesystem-portable (works on filesystems without ACL support).

## Verification

After the fix, re-run the E2E script (e.g., `/tmp/e2e_fase22_real.py`). Pandoc should succeed:

```
[conversion-worker] Converting /<path>/<bookId>/<file>.docx → /<path>/<bookId>/content.adoc
# No "withFile: permission denied" line
# Status transitions: converting → converted
```

Then check:

```bash
ls -la <project>/data/books/uploads/<bookId>/
# Should show: <file>.adoc (created with mentoria:ops-team ownership)
```

## Lesson

When the enjambre writes source code that creates directories under a multi-user setup, **the orchestrator's pre-flight check should include a `touch` test in a representative subdir**, not just a `ls` on the parent. `ls -la parent` showing `drwxrwsr-x` does NOT guarantee subdirs inherit the same mode. Setgid propagates group, not mode.
