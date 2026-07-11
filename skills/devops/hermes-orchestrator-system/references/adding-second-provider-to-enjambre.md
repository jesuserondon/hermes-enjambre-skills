# Adding a Second Provider to the Enjambre — Lessons from Z.AI GLM-5.2 Evaluation (2026-06-22)

> Future-sprint reference. Class-level pattern for "should we add provider X as a second model alongside DeepSeek V4 in the 12-profile enjambre?" Uses the 2026-06-22 Z.AI evaluation as the worked example.

## The general framework (4 questions)

Before adding ANY second provider, answer these in order. If the answer is "no" or "unclear" at any step, do NOT add the provider.

### 1. Does the new model WIN on a benchmark the current spine LOSES?

Don't add a second provider for "5% better" or "different style." Add it for benchmarks where the current spine is genuinely weaker and the new model is genuinely stronger. For DeepSeek V4-Pro, the spine is currently strong on:

- SWE-bench Verified (80.6%)
- LiveCodeBench (93.5%, #1 worldwide)
- Backend/algorithmic reasoning

If the new model wins on these, it's redundant. If it wins elsewhere, it's complementary.

### 2. Is the niche SMALL and AVOIDABLE (not a wholesale replacement)?

Cost-effective second providers occupy a small, defined niche that you can route to conditionally. Examples:

- Frontend/UI heavy code (GLM-5.2 wins here, #1 worldwide in Frontend Coding)
- Long-horizon 1M-context agentic sessions (GLM-5.2 #2 on PostTrainBench)
- Vision-heavy tasks (not text-only)

If the new model would need to replace the spine across the board, it's not a second provider — it's a migration, and that's a different decision.

### 3. What's the cost multiplier and is it worth it?

For Z.AI: GLM-5.2 is **5x more expensive** than DeepSeek V4-Pro per output token ($4.40/M vs $0.87/M). The math:

- If the niche occupies <20% of cards → cost increase is <100% on those cards, ~10-15% on the enjambre total
- If the niche occupies >50% of cards → cost doubles for marginal quality gain, usually not worth it

The 20% threshold is the rule of thumb. Below 20%, selective routing pays off. Above, you're better off migrating.

### 4. Is there a CODE-LEVEL mechanism to route conditionally?

Hermes does NOT have native routing by card content. You need either:

- Two separate profiles (`code-builder` + `code-builder-fe`) + dispatcher keyword matching
- A custom wrapper that rewrites the model field per card
- An LLM-based router (expensive, usually not worth it)

If none of these exist, the second provider sits unused (the "bought but not deployed" anti-pattern).

## The Z.AI case study (worked example)

### Step 1: Does GLM-5.2 win where DeepSeek loses?

| Benchmark | GLM-5.2 | DeepSeek V4-Pro | Winner |
|---|---|---|---|
| SWE-bench Pro | 62.1% | 55.4% | **GLM-5.2** |
| SWE-bench Verified | — | 80.6% | DeepSeek |
| LiveCodeBench | — | 93.5% (#1 worldwide) | DeepSeek |
| Frontend Coding | **#1 worldwide** | — | **GLM-5.2** |
| Long-horizon PostTrainBench | **#2 worldwide** | — | **GLM-5.2** |
| Cost per 1M output | $4.40 | $0.87 | DeepSeek (5x cheaper) |

GLM-5.2 wins in 3 specific niches: frontend coding, long-horizon agentic, SWE-bench Pro (large repo refactors). DeepSeek wins everywhere else.

### Step 2: Is the niche small?

Frontend tasks are estimated at 10-20% of all coding cards in the enjambre. Long-horizon multi-fase plans are <5%. Total niche: ~15-25%. **YES, small and avoid-able.**

### Step 3: Cost multiplier

GLM-5.2 at 15-25% of cards × 5x cost = +50-100% on those cards. With a budget cap (e.g. $5/sprint on `code-builder-fe`), total enjambre cost rises by ~10-15%. **Worth it IF quality wins are ≥10% in those niches.**

### Step 4: Code mechanism

Path: create `code-builder-fe` profile + patch `kanban-watcher.py` with frontend keyword routing. **Validates against `deepseek-v4-config.md` + `kanban-cli-quirks.md` recipes.**

## Critical gotchas with Z.AI specifically

1. **Provider name in Hermes is `zai`**, NOT `z.ai` or `z_ai`. Config:
   ```yaml
   model:
     default: glm-5.2
     provider: zai
     base_url: https://api.z.ai/api/paas/v4
     api_mode: chat_completions
     api_key: $GLM_API_KEY
   ```

2. **The Coding Plan endpoint** (`/api/coding/paas/v4`) is **strictly limited to approved tools** (Claude Code, Cline, Cursor, etc.) — Hermes is NOT in that list. Use the **general API endpoint** (`/api/paas/v4`) instead. TOS violation on the Coding Plan = 3 strikes → account ban.

3. **`.env` for the new profile must be copied from `strategist/`, NOT `default/`**. The default profile's `.env` has `OPENAI_BASE_URL` pointing to the wrong backend, which causes silent `protocol_violation` in the dispatcher. Recipe in `references/profile-env-porting.md`.

4. **Add the new profile to `ENJAMBRE_PROFILES` in `kanban-watcher.py` IN THE SAME SESSION.** Otherwise the watcher drops the new profile's completion events silently.

5. **GLM-5.2 cache hit is FREE during the off-peak promo** (through end of September 2026). After that, prices match the table above.

6. **Don't bother with `GLM-4.7-Flash` "free" tier** for production workers. The free tier throttles at 5-10 concurrent requests — the enjambre's 12 workers will exceed that within minutes of dispatcher start. Use it only for triage or one-off testing.

## Decision template (use for ANY future second-provider evaluation)

```
PROVIDER: _____________  (e.g. "Claude Opus", "GPT-5.5", "Mistral Large")
SPINE:    _____________  (current, e.g. "DeepSeek V4-Pro")

1. Win where spine loses?
   Benchmarks: ___, ___, ___
   Spine scores: ___, ___, ___
   New scores:  ___, ___, ___
   VERDICT: [ ] yes, [ ] no, [ ] marginal

2. Niche small and avoid-able?
   Estimated share of cards: ___%
   VERDICT: [ ] yes (under 20%), [ ] marginal, [ ] no

3. Cost worth it?
   Cost multiplier: ___x
   Total cost impact: ___%
   Quality gain: ___% in target niche
   VERDICT: [ ] yes, [ ] no, [ ] marginal

4. Code mechanism exists?
   [ ] second profile + dispatcher routing
   [ ] LLM router
   [ ] none — don't add yet
   VERDICT: [ ] yes, [ ] build first

FINAL: ADD ONLY IF 4/4 "yes" or 3/4 yes + 1 marginal.
```

## Reference files for implementation

- `references/deepseek-v4-config.md` — baseline profile config template
- `references/profile-env-porting.md` — how to copy `.env` correctly
- `references/kanban-cli-quirks.md` — preflight, dispatcher pitfalls
- `kanban-worker/SKILL.md` — worker contract (`kanban_complete`/`kanban_block`)

## When NOT to add a second provider

- Spine is <3 months old and unproven (consolidate first)
- The "improvement" is a benchmark number without observed pain
- The cost multiplier is >10x without a quality gain of >20%
- No code mechanism for conditional routing exists yet

## When TO add it

- Spine has a known, recurring gap that costs ≥1 sprint-quarter to debug around
- A new model wins by ≥10% on a benchmark relevant to that gap
- Cost is contained (≤20% of enjambre spend)
- Code mechanism is straightforward (profile split + keyword routing)

## Cross-reference

- Spine config: `references/deepseek-v4-config.md`
- Skill to invoke first: `kanban-orchestrator` (the orchestrator agent's playbook)
- Skill to invoke second: `multi-phase-orchestrator` (if rolling out across sprints)

Last updated: 2026-06-22. Pattern is reusable for any future "should we add provider X" decision.