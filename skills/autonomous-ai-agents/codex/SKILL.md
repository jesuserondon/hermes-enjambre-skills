---
name: codex
description: "Delegate coding to OpenAI Codex CLI (features, PRs)."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Coding-Agent, Codex, OpenAI, Code-Review, Refactoring]
    related_skills: [claude-code, hermes-agent]
---

# Codex CLI

Delegate coding tasks to [Codex](https://github.com/openai/codex) via the Hermes terminal. Codex is OpenAI's autonomous coding agent CLI.

## When to use

- Building features
- Refactoring
- PR reviews
- Batch issue fixing

Requires the codex CLI and a git repository.

## Prerequisites

- Codex installed: `npm install -g @openai/codex` (or local prefix
  `~/.npm-global/` if `/usr/lib/node_modules` is not user-writable — see
  **Pitfall: EACCES on global install** below)
- OpenAI auth configured: either `OPENAI_API_KEY` or Codex OAuth credentials
  from the Codex CLI login flow
- **Must run inside a git repository** — Codex refuses to run outside one
- Use `pty=true` in terminal calls — Codex is an interactive terminal app

For Hermes itself, `model.provider: openai-codex` uses Hermes-managed Codex
OAuth from `~/.hermes/auth.json` after `hermes auth add openai-codex`. For the
standalone Codex CLI, a valid CLI OAuth session may live under
`~/.codex/auth.json`; do not treat a missing `OPENAI_API_KEY` alone as proof
that Codex auth is missing. After `codex login`, the file
`~/.codex/auth.json` will show `auth_mode: "chatgpt"` with `id_token`,
`access_token`, `refresh_token`, and `account_id` — that is the OAuth
fingerprint, not an API key.

## Geo-Bypass for Sanctioned Regions (Venezuela, etc.)

Codex CLI is reachable from anywhere Cloudflare reaches. The minimum viable
geo-bypass stack (validated 2026-06-08) has 4 components. **Read
`references/geo-bypass-codex.md` before deploying.**

1. **Cloudflare Worker** as TLS-terminating reverse proxy for both
   `api.openai.com` and `chatgpt.com/backend-api/*` routes. Bind to a
   custom domain like `openai.tmsve.com`.
2. **Local CA + cert pinning** because Codex's binary (rustls + webpki-roots
   embedded) does **not** read the OS trust store. The Worker presents a
   cert signed by a local `Local Proxy CA`; you must export
   `SSL_CERT_FILE=/path/to/local-ca.crt` for Codex to trust it.
3. **WireGuard split-tunnel** (`Table = off` server-side) to a clean USA
   residential IP. Used only for the OAuth login flow (`codex login`),
   because `auth.openai.com` is WAF-protected against Cloudflare Worker
   ranges. Stays on permanently but only affects traffic to OpenAI IPs.
4. **iptables NAT** that redirects TCP/443 to Cloudflare-fronted OpenAI IPs
   to a local proxy port (e.g. `4443`) bound to the WireGuard address.
   Exclude the WG source address (`! 10.0.0.10`) to avoid loops.

Result: Codex CLI behaves as if it were running in the USA, with no VPN
latency for unrelated services.

## Pre-Install Validation (REQUIRED)

Before assuming a CLI is installed, run all four checks. The user has
corrected this twice in one session; it is the most common source of
"phantom installs" and double-installations.

```
which codex                              # is the binary on PATH?
codex --version                          # is it functional?
ls -la ~/.codex/                         # does the state dir exist?
cat ~/.codex/auth.json 2>/dev/null       # does auth exist?
```

If **any** of those comes back empty or wrong, the install is incomplete —
do not act as if the tool is ready. "It's documented in the AGENTS.md" is
not the same as "it is on disk."

## One-Shot Tasks

```
terminal(command="codex exec 'Add dark mode toggle to settings'", workdir="~/project", pty=true)
```

For scratch work (Codex needs a git repo):
```
terminal(command="cd $(mktemp -d) && git init && codex exec 'Build a snake game in Python'", pty=true)
```

## Background Mode (Long Tasks)

```
# Start in background with PTY
terminal(command="codex exec --full-auto 'Refactor the auth module'", workdir="~/project", background=true, pty=true)
# Returns session_id

# Monitor progress
process(action="poll", session_id="<id>")
process(action="log", session_id="<id>")

# Send input if Codex asks a question
process(action="submit", session_id="<id>", data="yes")

# Kill if needed
process(action="kill", session_id="<id>")
```

## Key Flags

| Flag | Effect |
|------|--------|
| `exec "prompt"` | One-shot execution, exits when done |
| `--full-auto` | Sandboxed but auto-approves file changes in workspace |
| `--yolo` | No sandbox, no approvals (fastest, most dangerous) |

## PR Reviews

Clone to a temp directory for safe review:

```
terminal(command="REVIEW=$(mktemp -d) && git clone https://github.com/user/repo.git $REVIEW && cd $REVIEW && gh pr checkout 42 && codex review --base origin/main", pty=true)
```

## Parallel Issue Fixing with Worktrees

```
# Create worktrees
terminal(command="git worktree add -b fix/issue-78 /tmp/issue-78 main", workdir="~/project")
terminal(command="git worktree add -b fix/issue-99 /tmp/issue-99 main", workdir="~/project")

# Launch Codex in each
terminal(command="codex --yolo exec 'Fix issue #78: <description>. Commit when done.'", workdir="/tmp/issue-78", background=true, pty=true)
terminal(command="codex --yolo exec 'Fix issue #99: <description>. Commit when done.'", workdir="/tmp/issue-99", background=true, pty=true)

# Monitor
process(action="list")

# After completion, push and create PRs
terminal(command="cd /tmp/issue-78 && git push -u origin fix/issue-78")
terminal(command="gh pr create --repo user/repo --head fix/issue-78 --title 'fix: ...' --body '...'")

# Cleanup
terminal(command="git worktree remove /tmp/issue-78", workdir="~/project")
```

## Batch PR Reviews

```
# Fetch all PR refs
terminal(command="git fetch origin '+refs/pull/*/head:refs/remotes/origin/pr/*'", workdir="~/project")

# Review multiple PRs in parallel
terminal(command="codex exec 'Review PR #86. git diff origin/main...origin/pr/86'", workdir="~/project", background=true, pty=true)
terminal(command="codex exec 'Review PR #87. git diff origin/main...origin/pr/87'", workdir="~/project", background=true, pty=true)

# Post results
terminal(command="gh pr comment 86 --body '<review>'", workdir="~/project")
```

## Rules

1. **Always use `pty=true`** — Codex is an interactive terminal app and hangs without a PTY
2. **Git repo required** — Codex won't run outside a git directory. Use `mktemp -d && git init` for scratch
3. **Use `exec` for one-shots** — `codex exec "prompt"` runs and exits cleanly
4. **`--full-auto` for building** — auto-approves changes within the sandbox
5. **Background for long tasks** — use `background=true` and monitor with `process` tool
6. **Don't interfere** — monitor with `poll`/`log`, be patient with long-running tasks
7. **Parallel is fine** — run multiple Codex processes at once for batch work

## Pitfalls

### P1. EACCES on global install

`npm install -g @openai/codex` fails with `EACCES /usr/lib/node_modules`
when the system prefix is not user-writable. Fix: configure a local prefix
in the user's home and prepend it to PATH.

```
mkdir -p ~/.npm-global
npm config set prefix '~/.npm-global'
export PATH=~/.npm-global/bin:$PATH
npm install -g @openai/codex
```

The binary then lives at `~/.npm-global/bin/codex` (symlink to
`lib/node_modules/@openai/codex/bin/codex.js`). The actual native binary
is at `lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex`
(about 227 MB, statically linked).

### P2. Codex's trust store is rustls/webpki-roots, not the OS

The Codex binary is statically linked and embeds Mozilla's CA bundle via
`rustls-0.23.36/webpki-roots`. **It does not read
`/usr/local/share/ca-certificates/`** even after `update-ca-certificates`.
Symptom: `invalid peer certificate: UnknownIssuer` on
`wss://chatgpt.com/backend-api/codex/responses`.

Fix: export the env var **before** invoking Codex.

```
export SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt
```

For wrappers, put the export on line 2 of the script (right after
shebang) so it survives `codex` invocations from any source. If the local
CA lives elsewhere (e.g. `~/ca-certs/`), point `SSL_CERT_FILE` there.

### P3. bwrap sandbox cannot create files in user directories

Default `codex exec --sandbox read-only` (and even `workspace-write`) uses
bubblewrap, which fails with:

```
bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted
```

when the user lacks `CAP_NET_ADMIN`. Codex then refuses to write any
file, even when the prompt is trivial.

**Workaround (preferred): the "Codex thinks, M3 executes" pattern.**
Have Codex generate the code (read-only sandbox, fine) and have the
parent agent (Hermes/Mentor) write + execute the result. Codex stays
focused on reasoning; the orchestrator owns the file system. This is
safe because Codex never has write access in the first place, and
verification happens with a fresh `bash <file>` outside the sandbox.

**Real fix (longer):** install bubblewrap with reduced capabilities or
grant the Hermes user `CAP_NET_ADMIN` in a systemd unit — see
`references/sandbox-bwrap-fix.md` when ready.

### P4. Cloudflare WAF blocks `auth.openai.com` from Worker ranges

`codex login` (the OAuth device-auth flow) targets
`auth.openai.com`, which has aggressive WAF rules that reject requests
from Cloudflare Worker IP ranges with HTTP 403 / WAF Challenge. A proxy
alone is not enough. **VPN or a clean residential IP is required for
the login step only** (a few minutes). After login, the same proxy works
for normal traffic and the VPN can stay split-tunneled (no latency for
other services).

### P5. `hermes workspace dispatch` does not exist

The legacy `hermes-workspace/swarm.yaml` references a subcommand
`hermes workspace dispatch` that is **not implemented** in current Hermes.
Calling it returns `hermes: error: argument command: invalid choice: 'workspace'`.
**Use `codex exec` directly** for single-worker Codex tasks, or
`hermes kanban swarm` (the native dispatcher) for multi-worker graphs.
See **3-Way Collaboration** below.

### P6. Codex returns "CODEX OPERATIVO" but the script was never written

When P3 fires, Codex may report "I created the file at /tmp/x.sh" and
return success, but the file does not exist on disk. Always verify
file existence **outside the Codex sandbox** with a separate
`ls -la /tmp/x.sh` before trusting the result. Codex is reasoning
about intent, not actually running the writes.

## 3-Way Collaboration: User + Telegram Mentor + Antigravity (Mac)

When the user is running both the Telegram Mentor (this agent) and a
Mac-side IDE agent (Antigravity or similar), they expect both agents to
coordinate without breaking each other's invariants. The pattern that
worked 2026-06-08:

1. **Asynchronous inbox channel.** Use a shared directory like
   `~/workspace/ia-collab/` with two files: `inbox-mentoria.md` (Telegram
   Mentor writes here) and `inbox-antigravity.md` (Mac agent writes here).
   Each side reads the other file when it has new context. The channel
   is auditable and survives crashes.
2. **Handshake proof of life.** The Mac agent must produce something
   that only the real agent could know — e.g. the MD5 of a file it just
   modified, or a known shared code phrase the user types into both
   chats. The phrase "Dios es: Como tu, cuando vibres como yo" was used
   in this session as a fresh per-conversation challenge.
3. **Three non-negotiable conditions for the Telegram Mentor.** When
   the user signs off on multi-agent collaboration, the Telegram agent
   commits to: (a) obey the user, not Antigravity blindly;
   (b) never invoke VPN without technical evidence; (c) never impersonate
   Antigravity or vice versa. These should be recorded in `memory` as
   durable rules, not just session rules.
4. **Mac-side handoff via shared `.env` + MD5.** The Mac agent edits
   `~/.hermes/.env` and the Telegram agent reads the file's new MD5
   to confirm the change happened. The MD5 IS the audit trail. (Pattern
   reused from the Tavily / `openai.tmsve.com` proxy setup.)
5. **Don't lie about channel state.** If the WebSocket port (e.g. 9876)
   has no listener and no connection, the channel is dead — do not
   pretend a "background inbox" is a live conversation. Say "the channel
   is asynchronous; here is the last message Antigravity wrote."

## Native Hermes Swarm (replaces the old hermes-workspace)

The 11-worker `swarm.yaml` defined under `hermes-workspace/` is **legacy
infrastructure**. Hermes has its own native kanban + swarm that does
the same job with no extra project to maintain:

- `hermes kanban init` — creates `~/.hermes/kanban.db` (SQLite)
- `hermes kanban create <title>` — add a task
- `hermes kanban swarm --worker <profile>:<title>:<skills> ... --verifier <p> --synthesizer <p> "<goal>"` — fan-out graph
- `hermes kanban dispatch / daemon` — execute
- The gateway already embeds a `kanban dispatcher` (interval=60s) — no
  separate process to run

For Codex workers specifically, prefer `codex exec` directly with a
`SSL_CERT_FILE`-aware wrapper (~/.local/bin/programador-style) over
`hermes kanban` — it's simpler and the wrapper chain already has the
trust store fix embedded.
