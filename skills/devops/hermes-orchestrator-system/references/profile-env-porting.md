# Profile `.env` Porting — How to avoid the `protocol_violation` cascade

> Companion to `hermes-orchestrator-system` §L2 (Profiles) and the pitfall
> "Profile `.env` must match the provider in `config.yaml`." This file
> documents the exact procedure verified 2026-06-08 when configuring 4
> programming profiles (`code-builder`, `code-reviewer`, `test-writer`, `qa`)
> for the Hermes enjambre.

## Symptom you are seeing

You `hermes profile create <name>` (or `mkdir -p` + `cp` from another
profile), set `provider: openrouter` in `config.yaml`, assign a Kanban card,
and the card returns `crashed` → `protocol_violation` →
`worker exited cleanly (rc=0) without calling kanban_complete or
kanban_block` → `gave_up` after 2 consecutive failures.

The same model on a different profile works fine. The same `config.yaml`
works fine when invoked directly with `hermes -p <name> chat --cli`.
**Direct invocation works; the dispatcher path does not. That asymmetry
points at environment, not at model behavior.**

## Root cause

The `.env` inside the new profile directory was copied from a profile
whose `OPENAI_BASE_URL` and `SSL_CERT_FILE` do not match the new profile's
`provider`. The most common pairs that break:

| Source profile's `.env` | Target profile's `config.yaml` | Result |
|---|---|---|
| `default`: `OPENAI_BASE_URL=https://openai.tmsve.com/v1`, `SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt` | `provider: openrouter` | OpenRouter calls routed to the OpenAI proxy → 401 / silent auth fail → `rc=0` exit without tool call |
| A Codex-auth profile: `OPENAI_BASE_URL=https://chatgpt.com/backend-api/codex`, `SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt` | `provider: openrouter` (or `provider: openai`) | Provider mismatch → connection error or unknown cert → `rc=0` exit |
| Any profile inheriting the wrong `SSL_CERT_FILE` for its proxy | Any | TLS handshake fails → silent exit |

`codex exec` (and any one-shot CLI invoked by the dispatcher) returns
`rc=0` *before* it tries to call `kanban_complete`. The dispatcher
interprets that as a protocol violation, not a crash, so the failure
mode is "silent `protocol_violation`" — easy to misdiagnose as the model
not knowing the tool.

## The procedure (verified 2026-06-08)

1. **Identify the target provider.** Look at the new profile's
   `config.yaml` `model.provider` field first. If you don't have a target
   in mind yet, decide it before touching `.env`.

2. **Find a profile that ALREADY works for that provider.** Use
   `hermes profile list` (shows `model` per profile) and pick one that
   is `ready` and has the same `provider` you want. For the 4-programmer
   fleet, the working source was `strategist` (the first OpenRouter
   profile validated, `provider: openrouter`, model `deepseek/deepseek-v3.2`).

3. **Copy the `.env` from the working source, not from `default`.**
   ```bash
   cp ~/.hermes/profiles/<working-source>/.env \
      ~/.hermes/profiles/<new-profile>/.env
   ```
   Do **not** copy from `default/` for any non-`openai` provider.

4. **Sanity-check the inherited lines.** `grep` for the 3 fields that
   cause 90% of the protocol-violation cascade:
   ```bash
   grep -E "OPENAI_BASE_URL|SSL_CERT_FILE|API_KEY" \
     ~/.hermes/profiles/<new-profile>/.env
   ```
   Confirm `OPENAI_BASE_URL` matches the proxy for your provider, and
   `SSL_CERT_FILE` points to a CA bundle that the proxy's cert chain
   chains to. The `default` profile uses `/etc/ssl/certs/ca-certificates.crt`
   (system bundle). The Codex-auth profiles use
   `/usr/local/share/ca-certificates/openai-proxy-ca.crt` (a local
   self-signed CA — only valid for the Codex proxy).

5. **Re-create the test card after fixing `.env`.** Old `blocked` cards
   stay blocked; you need a new one:
   ```bash
   hermes kanban unblock <old-id> 2>/dev/null || true
   hermes kanban create "TEST: di tu nombre, modelo y habilidad. UNA línea. \
     Llama kanban_complete al terminar." --assignee <new-profile>
   sleep 90 && hermes kanban show <new-id>
   ```
   Expected: `status: done`, `summary: ...`. If you see `protocol_violation`
   again, re-check step 4.

6. **Validate one profile at a time, not the whole fleet in parallel.**
   The dispatcher runs every ready card in parallel, so a config bug in
   one profile's `.env` causes simultaneous `protocol_violation` storms
   in 4-8 cards — and you can't tell which `.env` is wrong. Serial
   validation is cheaper than parallel debugging.

## Quick copy-paste recipe (the 4-programmer fleet)

```bash
# Source: strategist (validated openrouter + deepseek-v3.2)
SOURCE=~/.hermes/profiles/strategist/.env

for p in code-builder code-reviewer test-writer qa; do
  mkdir -p ~/.hermes/profiles/$p
  # config.yaml with per-profile model goes here
  cat > ~/.hermes/profiles/$p/config.yaml <<EOF
model:
  default: <per-profile-model>
  provider: openrouter
gateway:
  enabled: false
toolsets:
  - kanban
  - hermes-cli
agent:
  tool_use_enforcement: auto
  task_completion_guidance: true
EOF
  # .env: copy from a profile that already works for openrouter
  cp $SOURCE ~/.hermes/profiles/$p/.env
  # kanban-worker skill
  cp -r ~/.hermes/profiles/orchestrator/skills/devops/kanban-worker \
     ~/.hermes/profiles/$p/skills/devops/
done
```

## Why `hermes profile create` doesn't prevent this

`hermes profile create` (when it works) creates a profile skeleton
but does **not** populate `.env`. So even the "official" creation path
leaves `.env` to be inherited or hand-written. Treat `.env` as a manual
artifact; do not assume `hermes profile create` is enough.

## Where the .env pollution came from in this session

Two separate `.env`s polluted the new profiles:

1. **`default/.env` → `code-builder/.env`:** `default` has
   `OPENAI_BASE_URL=https://openai.tmsve.com/v1` (the OpenAI proxy for
   the `default` profile's `provider: openai` setup). That URL is
   *invalid* for an OpenRouter profile. Symptom: HTTP 401 on every
   OpenRouter call, model never sees the prompt, exits 0 silently.

2. **Codex-auth profile `.env` → test profiles:** the original
   `code-builder` profile was configured for `provider: openai-codex` with
   `OPENAI_BASE_URL=https://chatgpt.com/backend-api/codex` and
   `SSL_CERT_FILE=/usr/local/share/ca-certificates/openai-proxy-ca.crt`.
   When `.env` was copied to other new profiles, they inherited the
   Codex backend and the local-CA cert path. Symptom: connection to
   `chatgpt.com` fails (or 401 if it reaches), or TLS handshake fails
   on the cert.

The fix in both cases was the same: copy the working `strategist/.env`
(not `default/`, not the Codex profile's) into every new
OpenRouter profile.

## Cross-reference

- `devops:hermes-orchestrator-system` SKILL.md — main umbrella for
  the multi-agent setup, where the pitfall
  "Profile `.env` must match the provider in `config.yaml`" lives.
- `devops:kanban-orchestrator` SKILL.md — has the matching pitfall
  "Copying a profile by `cp -r` instead of `hermes profile create`",
  plus Common Patterns → "Codex as an input lane inside a Hermes worker"
  (with the ready-to-fill `templates/pmb-codex-lane-prompt.md`) for the
  Codex-as-Kanban-worker architecture rule.
