# DeepSeek V4 Enjambre Config (validated 2026-06-10)

Full pattern for a 12-profile Hermes enjambre running DeepSeek V4 (Pro + Flash) via the native `provider: deepseek` endpoint, not via OpenRouter. Verified end-to-end with a real cascade ("create Python script + pytest + upload to Drive") on 2026-06-10.

## Why native provider, not OpenRouter

DeepSeek V4 has thinking mode ON by default. When a worker makes a tool call, the next turn must include `reasoning_content` from the prior turn or the API returns 400. The OpenAI-compat client that OpenRouter exposes does NOT auto-normalize this between turns. Only the native `provider: deepseek` client does. (Confirmed: OpenClaw Issue #76018, GitHub Discussion #193953, AnswerOverflow #1497556757617180874.)

Bonus: input cache hit is **free** on the native endpoint (OpenRouter charges ~$0.0036/M). On a worker that runs 100 turns with the same system prompt, that's real money.

## Required `.env` entry

```bash
DEEPSEEK_API_KEY=sk-...
```

Append to `~/.hermes/.env`. Never paste this key in chat. The user pastes it themselves.

## Per-profile config template

```yaml
model:
  default: deepseek-v4-flash   # NO "deepseek/" prefix — that is the OpenRouter format
  provider: deepseek            # NOT openrouter
  base_url: https://api.deepseek.com
  api_mode: chat_completions
  api_key: $DEEPSEEK_API_KEY    # resolved from .env, NEVER literal
  extra_body:
    thinking:
      type: disabled            # enabled only for strategist + researcher
  # reasoning:                  # omit unless using enabled thinking
  #   effort: high              # values: low | medium | high | xhigh  (NO "max" — not supported)
gateway:
  enabled: false                # workers; default profile is the only gateway
toolsets:
  - kanban
  - hermes-cli
agent:
  task_completion_guidance: true
  tool_use_enforcement: auto
  max_turns: 25
  iteration_budget:
    max_iterations: 25
  loop_detection:
    same_tool_failure_threshold: 3
    on_threshold: report_blocked
```

## Validated 12-profile roster

| Profile | Model | Thinking | effort | Notes |
|---|---|---|---|---|
| orchestrator | deepseek-v4-flash | default | — | max_turns: 15 (TODO: bump to 30-40) |
| strategist | deepseek-v4-pro | **enabled** | high | needs reasoning |
| code-builder | deepseek-v4-pro | disabled | — | execution speed > reasoning depth |
| code-reviewer | deepseek-v4-flash | disabled | — | reading diffs, no reasoning needed |
| test-writer | deepseek-v4-pro | disabled | medium | medium effort enough |
| qa | deepseek-v4-flash | disabled | — | was Kimi K2.6:free → rate-limit hell |
| researcher | deepseek-v4-pro | **enabled** | **xhigh** | use xhigh, NOT max |
| inbox-triage | deepseek-v4-flash | disabled | — | high volume |
| km-agent | deepseek-v4-flash | disabled | — | high volume |
| maintainer | deepseek-v4-flash | disabled | — | short repetitive tasks |
| ops-watch | openai/gpt-4o-mini | — | — | UNCHANGED (cheapest, watchdog) |
| workspace | minimax/minimax-m3 | — | — | UNCHANGED (Honcho dialectic) |

## Verification protocol (run before any fleet test)

1. **API key alive**: `curl -X POST https://api.deepseek.com/v1/chat/completions -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" -d '{"model":"deepseek-v4-flash","messages":[{"role":"user","content":"OK"}],"max_tokens":10,"thinking":{"type":"disabled"}}'`. Expect 200 + `"content":"OK"`. If 401, the access_token is stale — refresh with `refresh_token` (see Drive section below for the same pattern applied to Google OAuth).

2. **One-card identity test per profile**: `hermes kanban create "TEST_ID: respondé solo con profile=X model=Y provider=Z base_url=W. Una línea." --assignee <profile>`. Wait 60-90s. Check `hermes kanban show <task_id>` → should be `done` with a one-line summary. **Run serially, not in parallel** — easier to debug one config bug at a time. (This is a Hermes-orchestrator-system rule: validate workers one at a time before parallel runs.)

3. **End-to-end cascade**: create a 3-step task (code + tests + upload) with `--assignee orchestrator`. Watch `hermes kanban show <id>` until done or gave_up. The orchestrator should auto-decompose via `kanban_decompose`. If it does not (it tried to do everything itself in the 2026-06-10 test), check `max_turns` — the 15 default is too low for 3+ step tasks.

## Post-timeout validation (CRITICAL)

When a worker times out, **the files often exist in the workspace even though `kanban_complete` was never called**. The dispatcher cleans up the workspace when the task reaches a terminal state. So if a task went `timed_out` / `gave_up`:

1. Check `ls ~/.hermes/kanban/workspaces/<task_id>/` IMMEDIATELY (workspaces may be GC'd).
2. If the workspace is gone, the worker may have uploaded outputs to a known location (Drive, /tmp, the user's home). Check the worker's profile workspace convention.
3. Independently validate the output: download from Drive, run pytest yourself, read the file. Do NOT trust the worker's `kanban_complete` summary as proof of correctness.

Example: the 2026-06-10 tax_calculator test — orchestrator timed out 2x at 15/15 iterations, but `tax_calculator.py` and `test_tax_calculator.py` were both correctly written in the workspace. MentorIA uploaded them to Drive and ran `pytest` independently → 6/6 passed. The work was right; the budget was wrong.

## Known bugs and quirks

- `effort: max` is silently ignored. Use `xhigh`.
- Thinking mode defaults to ON. With `max_tokens: 30` and thinking ON, the model spends all 30 tokens reasoning and returns `content: ""`. Always either set `max_tokens: 200+` OR `thinking: disabled` for short-output tasks.
- The dispatcher may auto-apply V4-Pro's higher output cost to a profile that should be V4-Flash if you don't double-check the `model.default` after edits. Always `hermes config show` after a config change.
- OAuth tokens (Google, etc.) and the DeepSeek API key are independent. A Drive failure does not mean a DeepSeek failure, and vice versa.

## Drive folder convention

For enjambre outputs:

- Parent: "Hermes MentorIA" (folder ID: `1Qggiyih-DT-V3hRce_iUQSwf1gbjsIpp`)
- Per-project subfolder: `enjambre/` (ID: `1V8iPV5JR4thLC4Ue5QHcC2iql0hdc9M2` in 2026-06-10 setup)
- When a worker uploads, it should know the folder ID. Either hardcode it in the task body or have the worker call a shared helper script.

## Cost baseline (2026-06-10, list prices)

| Model | Input cache miss | Input cache hit | Output |
|---|---|---|---|
| V4-Flash | $0.14/M | free | $0.28/M |
| V4-Pro (regular) | $0.27/M | free | $3.48/M |
| V4-Pro (promo) | $0.27/M | free | $0.87/M — promo ended 2026-05-31 |

The 2026-06-10 setup is past the promo, so the table reflects regular pricing.

## What this config does NOT cover

- Multimodal generation (V4 is text-only)
- Vision input (use M3 or GPT-4o for vision)
- Function-calling-heavy realtime (DeepSeek V4 tool calls work but are slower than native Anthropic)
- Long-running cron (`hermes cron create` with `--script` and `--no-agent` is the cheaper pattern for monitoring)
