# Common Service Quirks & Probes

Cheat-sheet for verifying the upstream service before installing an MCP or wiring a cron job. Each entry is: symptom → cause → quick probe → fix.

## n8n (self-hosted, local)

- **Probe:** `curl -s -m 5 -o /dev/null -w "%{http_code}\n" http://HOST:PORT/healthz`
- **Expected:** `200`
- **If 401 on /api/v1/workflows without auth:** auth is working (good — confirms you need an API key)
- **If connection refused:** n8n isn't running, or wrong host/port
- **API key location:** UI → Settings (gear, bottom-left) → API → Create API key

## n8n (Cloudflare-protected cloud)

- **Probe:** `curl -s -m 5 -o /dev/null -w "%{http_code}\n" https://HOST/healthz`
- **Expected:** `200` (no Cloudflare) or `302` (Cloudflare Access)
- **If 302 with `server: cloudflare` header:** Cloudflare Zero Trust is blocking programmatic access
- **If 302 redirects to a login page (e.g. `*.cloudflareaccess.com`):** you need a Service Token
- **Fix:** Cloudflare Zero Trust → Access → Service Auth → Create token → add `Cf-Access-Client-Id` and `Cf-Access-Client-Secret` headers to every request
- **Time-saver:** before spending 10 minutes debugging, curl the URL once. If it's 302 to login, stop and surface to the user.

## Linear

- **Probe:** `curl -s -m 5 -H "Authorization: LINEAR_KEY" https://api.linear.app/graphql -d '{"query":"{ viewer { id name } }"}'`
- **Expected:** JSON with `viewer` object
- **API key location:** linear.app/settings/api → Personal API keys
- **MCP catalog:** `hermes mcp install linear`

## GitHub

- **Probe:** `curl -s -m 5 -H "Authorization: token GITHUB_TOKEN" https://api.github.com/user | head -20`
- **Expected:** JSON with `login` field
- **Token location:** github.com/settings/tokens → Generate new token (classic) → select scopes (`repo`, `read:user`, etc.)
- **MCP:** not in catalog as of writing — use `github-pr-workflow` skill with token in `.env`

## Gmail / Calendar (Google Workspace)

- **Probe:** N/A — uses OAuth, no API key probe
- **Setup:** `gws` CLI (Google Workspace) — `pip install gws` then `gws auth login`
- **Permissions:** start with readonly scopes (`gmail.readonly`, `calendar.readonly`); expand to send scopes only after the user confirms the use case
- **MCP:** no canonical MCP — use the `google-workspace` skill, which wraps `gws`

## Notion

- **Probe:** `curl -s -m 5 -H "Authorization: Bearer NOTION_KEY" -H "Notion-Version: 2022-06-28" https://api.notion.com/v1/users/me`
- **Expected:** JSON with `bot` object
- **API key location:** notion.so/my-integrations → New integration → copy Internal Integration Token
- **MCP:** not in catalog — use the `notion` skill with `NOTION_API_KEY` in `.env`

## Cloudflare Access behind any service

If a service the user mentions is behind Cloudflare (302 to login), surface this to them early. Don't try to find a way through it; ask if they want a Service Token set up. Wasted cycles on this are the most common MCP setup failure.

## Detecting what's actually responding

```bash
# Full probe — shows headers, redirects, timing
curl -sIL -m 10 https://HOST/PATH

# Or with verbose
curl -v -m 10 https://HOST/PATH 2>&1 | head -40
```

Look for: `server: cloudflare` (Cloudflare proxy), `location:` (redirect target), `set-cookie:` (session cookie needed), `x-powered-by:` (the actual backend).

## API key format quick-reference

| Service | Prefix | Length |
|---|---|---|
| OpenAI | `sk-` | 51+ |
| Anthropic | `sk-ant-` | 100+ |
| OpenRouter | `sk-or-` | 40+ |
| GitHub PAT | `ghp_` | 40 |
| GitHub OAuth | `gho_` | 40 |
| Tavily | `tvly-` | 32+ |
| Linear | `lin_api_` | 40+ |
| Notion | `secret_` | 50 |
| Cloudflare Access | UUIDs | 36 |
| n8n | random hex | 64 |

If a key doesn't match its expected prefix, you probably copied the wrong value (e.g. the key ID, not the secret).
