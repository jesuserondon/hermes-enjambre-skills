# n8n MCP — Full Setup Recipe

## Catalog install (recommended first try)

```bash
# Will prompt for N8N_BASE_URL and N8N_API_KEY interactively.
# Use HERMES_YOLO=1 + stdin to keep it non-interactive.
HERMES_YOLO=1 HERMES_ACCEPT_HOOKS=1 \
  hermes mcp install n8n 2>&1 < <(printf "%s\n%s\n" "https://n8n.tmsve.com" "REPLACE_ME")
```

This clones `https://github.com/CyberSamuraiX/hermes-n8n-mcp.git` into `~/.hermes/mcp-installs/n8n/`, builds a venv, and prompts for credentials. The catalog install fails with "✗ install failed: N8N_BASE_URL is required" if the URL line is empty.

## Manual install (when catalog fails or you want a different source)

```bash
# 1. Clone the server source
git clone https://github.com/CyberSamuraiX/hermes-n8n-mcp.git \
  ~/.hermes/mcp-installs/n8n
cd ~/.hermes/mcp-installs/n8n
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Add to config via `hermes mcp add` (use HERMES_YOLO trick)
HERMES_YOLO=1 HERMES_ACCEPT_HOOKS=1 \
  hermes mcp add n8n \
  --command /home/<user>/.hermes/mcp-installs/n8n/.venv/bin/python \
  --args /home/<user>/.hermes/mcp-installs/n8n/server.py \
  --env N8N_BASE_URL=http://192.168.1.108:5678 N8N_API_KEY=*** 2>&1 < <(echo "Y")

# 3. Test
hermes mcp test n8n
```

## Generated config block

`hermes mcp add` writes a `mcp_servers:` block into `~/.hermes/config.yaml` (the file is normally protected against agent edits, but the CLI is allowed to write it):

```yaml
mcp_servers:
  n8n:
    command: /home/<user>/.hermes/mcp-installs/n8n/.venv/bin/python
    args:
      - /home/<user>/.hermes/mcp-installs/n8n/server.py
    env:
      N8N_BASE_URL: http://192.168.1.108:5678
      N8N_API_KEY: ${N8N_API_KEY}
    inherit_env: false
    enabled_tools:
      - health
      - list_workflows
      - get_workflow
      - find_workflows
      - list_executions
      - get_execution
      - recent_failures
      - export_workflow
```

## The 11 n8n tools (safety tiers)

**Read-only (safe to enable by default — 8 tools):**
- `health` — check n8n API reachability + optional Docker container status
- `list_workflows` — list all workflows, optional active filter
- `get_workflow` — fetch one workflow by ID, credentials redacted
- `find_workflows` — search by name/id/tag
- `list_executions` — recent executions, optional workflow_id + status filter
- `get_execution` — execution details (set `include_data=false` to avoid huge payloads)
- `recent_failures` — failed/error executions for triage
- `export_workflow` — workflow JSON for backup, credentials redacted

**Mutating (enable explicitly when needed — 3 tools):**
- `activate_workflow` — production mutation, treat with care
- `deactivate_workflow` — production mutation
- `container_logs` — Docker logs with simple redaction; only meaningful if n8n runs in Docker locally

## Generating the n8n API key

In n8n UI:
1. Settings (gear icon, bottom-left) → **API**
2. Click **Create an API key**
3. Label it (e.g. "Hermes MCP — production")
4. Save the key somewhere safe — n8n only shows it once
5. Paste it into `~/.hermes/.env`:
   ```
   N8N_API_KEY=***
   ```
6. Restart Hermes session so the new env var is picked up

## Cloudflare Zero Trust handling

`n8n.tmsve.com` is behind Cloudflare Access. Programmatic access requires one of:

**Option A — Cloudflare Service Token (cleanest):**
1. Cloudflare Zero Trust dashboard → Access → Service Auth → Create token
2. Save the `Client ID` and `Client Secret`
3. Add to the MCP env block:
   ```yaml
   env:
     N8N_BASE_URL: https://n8n.tmsve.com
     N8N_API_KEY: ${N8N_API_KEY}
     CF_ACCESS_CLIENT_ID: ${CF_ACCESS_CLIENT_ID}
     CF_ACCESS_CLIENT_SECRET: ${CF_ACCESS_CLIENT_SECRET}
   ```
4. The n8n MCP server must forward these as `Cf-Access-Client-Id` and `Cf-Access-Client-Secret` headers — the upstream server.py may need a small patch (check the source)

**Option B — Bypass Access for the API path (less secure):**
Add a Cloudflare Access policy that allows the specific `/api/*` path without auth. OK for solo use, not for multi-tenant.

**Option C — Use the local instance only (simplest):**
If `192.168.1.108:5678` is reachable from the same network, point the MCP there and skip the cloud entirely. The cloud is only needed when the Mac mini is unreachable (off-site, network down).

## Validation recipe

```bash
# After install, verify each layer:
hermes mcp list                          # server shows as "✓ enabled"
hermes mcp test n8n                      # connected, 11 tools discovered

# In a new Hermes session, the `n8n__list_workflows` tool should be available.
# Call it with no args; expect a JSON list of workflows (or empty if none).
```

If `list_workflows` returns 401: API key wrong or not loaded. Verify `.env` and restart the session.
If it returns 302 to a login page: Cloudflare is intercepting. Use Option A above.
If it returns empty array: n8n is reachable, no workflows exist yet — create one in the UI.
