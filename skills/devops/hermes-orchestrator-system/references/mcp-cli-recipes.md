# MCP CLI Recipes

## The two install paths

```bash
# Path 1: from the official Nous catalog
hermes mcp install <name>           # e.g. n8n, linear

# Path 2: custom (any source)
hermes mcp add <name> \
  [--url <http-endpoint> | --command <exec> --args <a1> <a2>] \
  [--auth {oauth,header}] \
  [--env KEY=VAL KEY2=VAL2]
```

`hermes mcp install` clones + bootstraps from a manifest.yaml; `hermes mcp add` registers an already-built server.

## The interactive-prompt problem

Both `mcp install` and `mcp add` will eventually prompt:

```
Enable all 11 tools? [Y/n/select]:
```

If you don't answer, the command times out and the server is *not* written to config. The shell returncode is 0 so you don't notice. Always use:

```bash
HERMES_YOLO=1 HERMES_ACCEPT_HOOKS=1 \
  hermes mcp add <name> ... 2>&1 < <(echo "Y")
```

The `HERMES_YOLO=1` env var is what unblocks the prompt. `HERMES_ACCEPT_HOOKS=1` is needed if any sub-hook is also interactive. Redirecting stdin to `echo "Y"` is the belt-and-suspenders backup.

## Catalog MCPs available

```
$ hermes mcp catalog
linear     available    Find, create, and update Linear issues, projects, and comments
n8n        available    Manage and inspect n8n workflows from Hermes
```

Catalog MCPs are pre-approved by Nous. Anything not in the catalog needs `hermes mcp add` with a custom source.

## Adding a custom stdio MCP (e.g. a Python server)

```bash
# 1. Install/build the server somewhere
git clone https://github.com/example/mcp-server.git ~/.hermes/mcp-installs/mything
cd ~/.hermes/mcp-installs/mything
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Register it
HERMES_YOLO=1 hermes mcp add mything \
  --command /home/<user>/.hermes/mcp-installs/mything/.venv/bin/python \
  --args /home/<user>/.hermes/mcp-installs/mything/server.py \
  --env MY_API_KEY=*** \
  2>&1 < <(echo "Y")

# 3. Test
hermes mcp test mything
```

## Adding a custom HTTP/SSE MCP

```bash
hermes mcp add mything --url https://mcp.example.com/sse
# Or with bearer auth
hermes mcp add mything --url https://mcp.example.com/sse --auth header
# Then store the bearer token in .env as MCP_MYTHING_TOKEN and
# reference it in config.yaml (or update the MCP's expected env var name)
```

## Inspecting and editing enabled tools

```bash
hermes mcp configure <name>    # interactive — shows toggle list
hermes mcp list                # shows current tool count + status
```

Direct edit: `~/.hermes/config.yaml` → `mcp_servers.<name>.enabled_tools` — comment out tools you don't want exposed.

## Common errors

| Error | Cause | Fix |
|---|---|---|
| `Cancelled — server not saved` | Interactive prompt timed out, no Y provided | Re-run with `HERMES_YOLO=1` and stdin |
| `✗ install failed: <ENV_VAR> is required but no value was provided` | Catalog install prompt received empty stdin | Pipe non-empty defaults: `<(printf "https://x\nMY_KEY\n")` |
| `Connect ECONNREFUSED` | MCP server tried to reach a service that's not up | Verify the upstream service (e.g. n8n) is running and reachable |
| `401 unauthorized` | API key wrong or not loaded into the env | Check `.env`, restart session |
| `302 Found` (Cloudflare) | Cloudflare Access blocking programmatic access | Use Service Token, see `n8n-mcp-setup.md` |
| Tools list is empty after install | Server didn't expose any tools (bad build, missing deps) | Re-run `.venv/bin/pip install -r requirements.txt` in the install dir |
