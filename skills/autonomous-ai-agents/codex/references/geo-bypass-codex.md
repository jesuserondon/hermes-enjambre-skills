# Geo-Bypass for Codex CLI (Venezuela stack)

Validated end-to-end on 2026-06-08 with Codex CLI 0.137.0, ChatGPT Plus
OAuth, GPT-5.5 model, on a Mac mini at `192.168.1.108` behind a
Cloudflare-fronted domain `tmsve.com`.

## Components

```
┌─────────────────────────────────────────────────────────────┐
│  Mac mini (192.168.1.108)                                   │
│                                                              │
│  Codex CLI                                                   │
│  ┌────────────────────────────────────────────────────┐     │
│  │ rustls + webpki-roots (embedded Mozilla CA bundle) │     │
│  │ reads SSL_CERT_FILE → trusts Local Proxy CA        │     │
│  └────────────────────────────────────────────────────┘     │
│       │                                                      │
│       │ TCP/443 to OpenAI IPs                               │
│       ▼                                                      │
│  iptables NAT (PREROUTING)                                  │
│  -d <Cloudflare-OpenAI-IP>  !  --source 10.0.0.10          │
│      REDIRECT --to-ports 4443                                │
│       │                                                      │
│       ▼                                                      │
│  codex-proxy.service (Node.js) on 127.0.0.1:4443            │
│  bound to 10.0.0.10 (WireGuard address)                    │
│  presents cert signed by Local Proxy CA                     │
│       │                                                      │
│       ▼                                                      │
│  WireGuard wg_miami (split-tunnel)                          │
│  - endpoint 108.65.120.251:51820 (USA residential)         │
│  - Table = off server-side (split-tunnel)                   │
│  - allowed-ips 0.0.0.0/0 (catches OpenAI traffic)           │
│       │                                                      │
└───────┼──────────────────────────────────────────────────────┘
        │
        ▼
   Cloudflare Worker
   openai-proxy-tmsve → openai.tmsve.com → api.openai.com
   (handles api.openai.com and chatgpt.com/backend-api/*)
        │
        ▼
   OpenAI / ChatGPT (sees USA IP, no geo-block)
```

## What goes wrong if you skip a step

| Missing piece | Symptom |
|---|---|
| No `SSL_CERT_FILE` | `invalid peer certificate: UnknownIssuer` on every wss://chatgpt.com/backend-api/codex/responses attempt |
| No VPN during login | `codex login` fails with WAF 403 (Worker ranges blocked) |
| No iptables | Codex connects directly to OpenAI from Venezuela IP → 403 geoblocked |
| No WireGuard address on proxy | iptables loops (NAT redirects to itself) |
| `Table = on` on the WireGuard peer | ALL traffic routed through VPN, latency on Plex/Immich/etc. |

## The trust-store fix (the only non-obvious bit)

The Codex binary is statically linked and uses `rustls-0.23.36` with
`webpki-roots` for certificate validation. It does **not** consult
`/etc/ssl/certs`, `/usr/local/share/ca-certificates/`, or any
OS-managed trust store. The env var `SSL_CERT_FILE` is respected,
which is why exporting it works.

Verified by running `strings` on the binary and grepping for
"webpki" / "system root certificates" — those strings are present in
the error paths, confirming the trust store is the binary itself.

**Implication for other Rust tools (cargo, ripgrep, fd with TLS,
static-linked tools):** the same `SSL_CERT_FILE` workaround applies
whenever you front them with a corporate / local-CA proxy.

## Commands that worked end-to-end

```bash
# 1. Validate (pre-install check from the SKILL.md)
which codex
codex --version            # codex-cli 0.137.0
ls -la ~/.codex/auth.json  # should show {"auth_mode":"chatgpt",...}
cat ~/.codex/auth.json | head -3

# 2. One-shot proof of life
SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt \
codex exec --skip-git-repo-check --sandbox read-only \
  "Di exactamente: CODEX OPERATIVO"

# Expected: response is "CODEX OPERATIVO", tokens used 7,000-10,000.
# No "UnknownIssuer" errors. No reconnect loop. ~30s wall time.

# 3. Wrapper pattern (~/.local/bin/programador)
#!/bin/bash
export SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt
export PATH=~/.npm-global/bin:$PATH
codex exec --skip-git-repo-check --sandbox workspace-write "$@"
```

## OAuth login flow (one-time, 2 minutes, VPN on)

The Mac-side agent (Antigravity in our case) ran:

```
codex login   # interactive, opens browser, requires USA-residential IP
```

This produced the `~/.codex/auth.json` shown above. The VPN split-tunnel
stays on permanently after login; iptables + the local proxy handle the
rest, and the VPN only adds latency to OpenAI-bound traffic (which is
exactly what we want — that traffic wants to look like it's from the
USA anyway).

## What I would do differently next time

- Put `SSL_CERT_FILE` into a systemd drop-in for any service that
  shells out to `codex`, not just the wrappers. Sooner or later, a
  background job will forget to export it.
- Set up the Cloudflare Worker FIRST (before touching auth or VPN),
  because the Worker is the only piece the user has to do in the
  Cloudflare dashboard — everything else is local config.
- Don't try to install bubblewrap with `CAP_NET_ADMIN` on the Hermes
  user. The "Codex thinks, M3 executes" pattern is safer and faster.
