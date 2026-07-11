# Cross-Session Continuity and Agent Delegation

When the user asks "do you remember X from yesterday?" or "why do I have to use a single chat?", these are the canonical answers and the tools behind them.

## Cross-session memory — what's actually persistent

| Layer | Where | What it carries | Survives new chat? |
|---|---|---|---|
| **Persistent memory** | `~/.hermes/memory/` (or Honcho) | Facts, rules, user profile, contact list, formatting preferences | ✅ YES — injected at session start |
| **Honcho memory** | `~/.hercho-data/` (self-hosted) | Distilled summary of past conversations, peer card, key events | ✅ YES — consolidated by the deriver every 5-30 min |
| **Session log (SQLite)** | Hermes session DB | Full conversation transcripts, FTS5-searchable | ✅ YES — queryable with `session_search` |
| **Live conversation context** | The current turn's `messages[]` | The immediate back-and-forth | ❌ NO — dies when the session closes |
| **Per-tool output / LLM window** | The model's `context` | The 200k-ish tokens of "what's in my head right now" | ❌ NO — bounded; long sessions start forgetting the start |

**The honest answer to "¿pierdo lo que hablamos?"**: the *facts* persist (memory + Honcho), the *live thread* doesn't. Each new chat starts with the facts re-injected as context, but the specific turn-by-turn exchange of yesterday is gone unless you query `session_search`.

## Three tools that simulate JARVIS-style continuity

Apply in order of effort, smallest first:

### 1. `--continue` flag (zero setup, biggest win)
- What: reopens the LAST session instead of creating a new one
- When: when the user sends a follow-up hours later and wants the live thread back
- Cost: 0 tokens, 0 setup
- Catch: only works if the session was saved (most are, unless `--no-save` was passed)

### 2. `session_search` auto-inject (small effort)
- What: at the start of each new session, automatically search the last 5 sessions, summarize top topics, and inject as context
- When: when the user frequently opens new chats and you want to greet them with "I see we were working on X yesterday"
- Cost: ~2-3s startup latency, ~500 tokens injected
- Setup: configurable per-platform via the gateway's `startup_session_summary` flag

### 3. Honcho peer card enrichment (most effort, deepest)
- What: have Honcho summarize the user (Jesús) into a stable peer card — preferences, projects, recent decisions — and inject at start of every session
- When: when the user wants the agent to genuinely "know" them across weeks, not just days
- Cost: requires Honcho self-hosted (`honcho-self-host-recipe`), deriver running, ~5-10 conversation cycles to stabilize
- Caveat: peer_card is built from assistant messages (LLM output), not user messages. If you want both, enable `peer_card.include_user_turns` in Honcho's `[dialectic]` config.

**Default recommendation for this user**: enable `--continue` by default + Honcho peer card injection. Skip `session_search` auto-inject (Honcho supersedes it once stable).

## Profile vs Subagent — the terminology clarification

User got confused: "¿es lo mismo que un subagente?" The honest answer is NO, they're different concepts with different cost/parallelism tradeoffs.

| Concept | What it is | Model | When spawned | Cost |
|---|---|---|---|---|
| **Profile** | Same Hermes agent, different `enabled_toolsets` / `skills` | SAME primary model (e.g. `minimax-m3`) | On-demand, sequential | Same per-token cost |
| **Subagent** | Isolated subprocess, own context window | CAN be a different model (Claude Opus, Gemini Flash, GPT-4, etc.) | On-demand, parallel | Potentially 10-100x more expensive per call |

**Profile** = "give me a different hat to wear" (coder-hat, ops-hat, research-hat). Same brain, different toolkit.

**Subagent** = "hire a contractor with a different brain" (Opus for tricky code, Flash for bulk classification). Different brain, isolated context, can run in parallel.

### When to use which

- **Profile**: user wants a recurring focused mode (e.g. "every time I say 'switch to ops mode', only show me server health, not creative ideas")
- **Subagent**: a single task benefits from a different model's specialty (e.g. "ask Claude Opus to review this 500-line refactor for edge cases I missed")
- **Subagent IN PARALLEL**: 3 subagents each summarizing one article, results merged at the end

### The hermes config (2026-06-04)

The user has 1 primary model (`minimax-m3`) and 1 fallback (`gemini-2.5-pro` via OAuth). For a real plenipotentiary orchestrator, the recommended setup is:
- **Primary**: `minimax-m3` (the current main)
- **Fallback**: `gemini-2.5-pro` (already wired)
- **Specialized subagents on-demand**:
  - `claude-opus-4` (or similar) for code review — costs more, used sparingly
  - `gemini-2.5-flash` for bulk classification/summarization — cheaper, 20x faster
  - Local `llama-cpp` for ultra-private tasks (audio transcripts, sensitive email drafts)

These are NOT created by default. The user creates them when the cost/quality tradeoff makes sense. Until then, profile-based work is the right default.

## The "JARVIS" gap (honest framing)

A real JARVIS has:
- Persistent memory that grows over years, not days ✅ (Honcho + memory get us most of the way)
- Perfect recall of any past conversation ❌ (we have search, not full recall)
- A 200k-token context window that's "infinite" in practice ⚠️ (technically 200k is the cap, so 50+ turn sessions degrade)
- Parallel multi-agent cognition by default ❌ (we have to explicitly delegate)

The user expects JARVIS. We deliver a very-good-JARVIS-shaped-tool. Be honest about the gap when they ask, don't oversell.

## User's specific session (2026-06-04)

User asked: "si abro otra sesión o chat, pierdes lo que hemos hablado?"

Honest answer given:
- **Facts**: NO, persist (memory + Honcho)
- **Live thread**: YES, unless you use `--continue` to reopen
- **JARVIS-style continuity**: achievable with the 3 tools above, each adds a layer
- **Single-chat mandate**: NOT required, but convenient for long work

The user accepted this and moved on without requiring a fix. Future sessions should default to opening with "lo último que hicimos fue X" via Honcho peer card injection, if available.
