# CRITICAL_SERVICES Watchdog Pattern

> **Class-level rule:** every Docker container on this host MUST be registered in the `CRITICAL_SERVICES` array of `scripts/server_watchdog.sh`. If a container is not listed, silent failures are possible — the watchdog won't alert.

This file documents the pattern, the registration procedure, and worked examples for the kinds of services that get added over time. The watchdog script itself lives at `scripts/server_watchdog.sh` (in this skill).

---

## Why this rule exists

In June 2026, Honcho was deployed as 4 Docker containers (api, deriver, postgres, redis). The user pointed out — correctly — that without explicitly registering them in the watchdog, MentorIA would not be alerted if Honcho's deriver crashed or Honcho's API went unhealthy. The default watchdog at that time only checked for `exited` containers in general, not for a specific allowlist, and didn't validate health endpoints.

The fix: a `CRITICAL_SERVICES` allowlist with per-service health endpoints. The user mandated: *"cada vez que incluyas un docker nuevo, este debe ser ingresado en el watchdog"*. This file encodes that mandate so future agents inherit it.

---

## The procedure (5 steps)

When you add a new Docker container to this host, do this **in the same workflow** — not as a follow-up.

### Step 1 — Identify the container name

```bash
docker ps --format "{{.Names}}" | grep <service>
# Or for a freshly-installed service: docker compose -f <path> ps
```

### Step 2 — Find a health endpoint (if any)

- If the container exposes `/health`, `/healthz`, `/ready`, or similar → use it
- If not, leave the health URL empty (the watchdog will only check that the container is `running`)
- If you're not sure, check the upstream docs or `curl -sf http://host:port/` after starting it

### Step 3 — Edit the script

```bash
${EDITOR:-nano} ~/.hermes/scripts/server_watchdog.sh
# Also update the skill copy:
${EDITOR:-nano} ~/.hermes/skills/devops/hermes-orchestrator-system/scripts/server_watchdog.sh
```

Add one line to the `CRITICAL_SERVICES=("...")` array:

```bash
# === My new service ===
"my-new-service|http://127.0.0.1:9000/health"
# Or with no health endpoint:
"my-new-service|"
```

### Step 4 — Validate syntax

```bash
bash -n ~/.hermes/scripts/server_watchdog.sh
# Both copies (host + skill) must pass
```

### Step 5 — Test

```bash
# 1. Confirm silent when everything's OK
~/.hermes/scripts/server_watchdog.sh
# Expected: no stdout, exit 0

# 2. Confirm it actually catches a failure
docker stop my-new-service
~/.hermes/scripts/server_watchdog.sh
# Expected: alert with "my-new-service CAÍDO"
docker start my-new-service
```

If the test passes, you're done. The next cron tick (hourly) will silently run the watchdog; if the service dies, the user gets a Telegram alert.

---

## Current CRITICAL_SERVICES list (as of 2026-06)

| Container | Health URL | Why it's critical |
|---|---|---|
| `n8n` | `http://192.168.1.108:5678/healthz` | Workflows + automations depend on it |
| `honcho-api` | `http://127.0.0.1:8001/health` | API of the persistent memory layer |
| `honcho-deriver` | (none) | Background worker that builds the user model |
| `honcho-postgres` | (none) | Honcho's vector store |
| `honcho-redis` | (none) | Honcho's task queue |
| `portainer` | (none) | Docker management UI |
| `cloudflared` | (none) | Tunnel; if it dies, public-facing services die |
| `uptime-kuma` | (none) | External uptime monitor |
| `homepage` | (none) | Dashboard (informational) |
| `adguardhome` | (none) | Local DNS |
| `filebrowser` | (none) | File management UI |

**Not in CRITICAL_SERVICES (intentionally):** `plex`, `jdownloader`, `qbittorrent`, `metube`, `immich_*`. These are personal-use services that don't affect MentorIA's operation. If the user later asks for one to be alerted on, add it then.

---

## How a service gets auto-repaired

The watchdog has three auto-repair paths built in:

1. **Hermes gateway** → `hermes gateway start` (if not running)
2. **Docker daemon** → `systemctl start docker` (if not responding)
3. **honcho-deriver** → `cd ~/honcho-data && docker compose up -d deriver` (if not running)

Everything else in `CRITICAL_SERVICES` is **alerted but not auto-repaired**. The user decides whether to restart. This is intentional — auto-restarting arbitrary containers can cause cascade failures (e.g. restarting Postgres when Honcho API is mid-query).

**To add a new auto-repair path:** add a block in the "Auto-repair" section of the script, modeled on the honcho-deriver pattern.

---

## What the alerts look like

When something fails, the watchdog emits to Telegram (via the cron job's `deliver=origin`):

```
🚨 *ALERTAS SERVIDOR* — 2026-06-04 13:55
🐳 *honcho-deriver CAÍDO* (0d, estado: exited)
🧠 *honcho-deriver reiniciado automáticamente*
```

When everything is OK, **nothing is sent** — that's the whole point of the watchdog pattern (see `references/cron-patterns.md` for the philosophy).

---

## Common pitfalls when extending CRITICAL_SERVICES

- **Don't use container IDs** — use the human-readable container name (`honcho-api`, not `b5ebc5561f58`).
- **Don't probe a port that's bound to a different host** — if the service runs on the host's LAN IP, use that; if it's only inside Docker, you can probe `127.0.0.1` if the port is mapped.
- **Don't include auto-spawned sidecars** — if a container is part of a compose stack and is recreated by the stack manager, registering it individually leads to false alerts.
- **Test before merging** — Step 5 above is non-negotiable for any new entry.

---

## Cross-references

- `scripts/server_watchdog.sh` — the script being extended
- `references/cron-patterns.md` — why silent-on-OK is the correct behavior
- `references/service-probes.md` — common health endpoint URLs and probes
- `devops:honcho-self-host-recipe` — Honcho's install procedure explicitly references the CRITICAL_SERVICES registration step
