---
name: validate-skill-in-production
description: "(pre-DEPLOY/INSTALL, no pre-CREATE) Before declaring a skill \"GO\" for production install, run 3 real smoke tests against a real account. Catches bugs that pytest mocks miss."
tags: [kanban, validation, deploy, smoke-test, pre-deploy, R29]
version: 1.1.0
created: 2026-06-23
updated: 2026-06-23
author: MentorIA + Jesús Rondón
license: MIT
platforms: [linux, macos]
related_skills: [devops:skill-preflight-mandatory, devops:meta-orquestador-v2]
metadata:
  hermes:
    tags: [kanban, validation, deploy, smoke-test, pre-deploy, R29]
    related_skills: [devops:skill-preflight-mandatory, devops:meta-orquestador-v2]
---

# Validate a Skill in Production Before GO

## When to use this skill

The enjambre (Kanban swarm) just finished Fase N of a skill that touches external APIs (Google, GitHub, AWS, SendGrid, Pabbly, etc.) and the QA worker reported `GO`. **Do NOT install in production yet.** Run smoke tests in production first.

**Trigger phrases from the user:** "instala en producción", "déjalo listo", "GO", "ciérralo", "ya".

## Why this skill exists

- Pytest with mocks cannot reproduce incompatible flag combinations in real APIs.
- Code reviewers reading static diffs miss interaction bugs (e.g. `orderBy=startTime` + `singleEvents=False` → 400).
- "GO" from a worker is GO for *correctness vs spec*, NOT for *correctness vs real-world API behavior*.

## The 3-Smoke-Test Rule (mandatory)

For every new function or subcommand the enjambre added to a skill, run these 3 smoke tests in production with a real account, using real but disposable inputs (yourself, not clients):

1. **CREATE / SEND** — invoke the new write operation. Use your own email/event/file as target.
2. **READ / LIST** — invoke the corresponding read operation. Confirm the write actually persisted.
3. **DELETE (reversible)** — invoke the cleanup. Always `trash` not `permanent`. Always reversible.

If all 3 pass: install in production (with backup).
If any fails: **do not install**. Report the bug → patch → re-run the failed test → then install.

## Exact pattern (bash)

```bash
# Backup first (regla 6, immutable)
cp ~/.hermes/skills/<category>/<skill>/scripts/<api>.py \
   ~/.hermes/skills/<category>/<skill>/scripts/<api>.py.bak-pre-F<N>-$(date +%Y%m%d-%H%M%S)

# Smoke 1: CREATE/SEND (use own account, not a client)
python3 -c "from <module> import new_func; print(new_func(real_input))"

# Smoke 2: READ/LIST
python3 -c "from <module> import new_list; print(new_list())"

# Smoke 3: DELETE reversible
python3 -c "from <module> import new_delete; print(new_delete(id, permanent=False))"
```

## Pitfalls (these are the ones that bit us)

1. **Mocks ≠ reality.** Combination of flags the mock doesn't validate (e.g. `orderBy=startTime` + `singleEvents=False` in Google Calendar API) passes pytest but fails with `HttpError 400` in production. Always exercise the real API.

2. **API responses change shape between versions.** Mocks pin to the schema you coded against, but Google/GitHub/etc. add/remove fields silently. Real execution surfaces this.

3. **Scope errors are cryptic.** A token missing `calendar.events` scope fails with `403 insufficient authentication` or `400 invalid_grant`, not with "you forgot scope X". Real execution surfaces this; tests with the same token mock return success.

4. **The "user data" trap.** Never use a real client's email/event/contact for smoke tests. Always use the operator's own account (or a disposable QA account).

5. **Synchronize workspace ↔ ~/.hermes after every fix.** When you patch a bug found by smoke testing, the patch lives in both `~/.hermes/skills/.../scripts/<api>.py` AND `<workspace>/<api>.py`. They must match. Use `cp` in both directions and verify with `diff`.

6. **Assign the smoke test to the `qa` profile, NOT a code-builder/test-writer profile (2026-06-12).** The qa profile is the only one with the right API token + scopes + the behavioral template to "exercise like a real user, report like a tester." A code-builder running the smoke will likely just call the function and report the result, not exercise edge cases. The qa profile is also less likely to "fix the bug while I'm at it" — the whole point of the smoke is to FIND bugs, not silently resolve them.

7. **"GO condicional" is a valid end-state, not a failure (2026-06-12).** If the 3 mandatory smoke tests all pass BUT the qa discovers pre-existing bugs in extra tests (like B1, B2 in the google-workspace F2 closure), the recommendation is **GO condicional**: install the patch, register the bugs as new cards for the next phase. Do NOT block install just because pre-existing bugs surfaced. The smoke's job is to verify the patch didn't introduce regressions — anything beyond the patch's scope is new work, not a blocker for the current phase.

8. **The smoke test catches the bug the code-reviewer missed (2026-06-12 verified).** The 2026-06-12 google-workspace F2 closure had code-reviewer T2.5 APPROVED 8/10, then T2.5-bis (reviewing the stress tests) found a 1 BLOCKER + 2 MINOR (NOT 8/8). The smoke test T2.8 then caught 2 MORE pre-existing bugs (B1, B2) that neither code-reviewer nor pytest caught. **The chain code-builder → code-reviewer → pytest → smoke is non-redundant — each layer catches different classes of bugs.** Removing any layer leaves a class of bug undetected.

9. **The "self-block with review-required" pattern is normal, not a failure (2026-06-12).** The qa worker will typically end with `status: blocked, reason: 'review-required: <report>'` instead of `status: done`. The orchestrator (you) is expected to read the report, decide GO/NO-GO, and close the card via `hermes kanban unblock` + `hermes kanban complete`. See `references/kanban-cli-quirks.md` → "code-reviewer and qa routinely self-block with review-required" for the exact 3-command sequence.

10. **Validate the new specialist profile's `api_mode` BEFORE running the first smoke test (2026-06-12, qa-visual incident).** When a new specialist profile (like `qa-visual` or any profile using a non-OpenAI provider) is created by code-builder, the `api_mode` field in `config.yaml` may be guessed wrong. For the `minimax` provider built-in (see `plugins/model-providers/minimax/__init__.py`), the correct `api_mode` is `anthropic_messages` — the `base_url` ends in `/anthropic` precisely because it expects Anthropic-format messages. If code-builder defaulted to `chat_completions`, the first `hermes chat -p <new-profile>` fails with `HTTP 404` before any smoke can run. **Pre-flight check:** read the provider's `__init__.py` to confirm `api_mode`, then run `hermes chat -p <profile> -q "respondé solo tu nombre"` ONCE serially. Only when it answers correctly should you run the 3-smoke test rule.

## Anti-pattern (do NOT do this)

- ❌ "The 40/40 tests passed, so it's GO." → Mocks can't catch real-API interaction bugs.
- ❌ "I'll install in production and then test." → Bad bug = bad data in real account. Smoke test FIRST, install AFTER.
- ❌ "I'll skip the read/list smoke because the create worked." → Persistence bugs (write succeeded but didn't persist) need a read to confirm.
- ❌ "I'll skip the delete because we want to keep the test artifact." → Cleanup is part of the contract; verify it.
- ❌ "The smoke found a pre-existing bug — I'll archive the smoke card and move on." → That hides the gap. Either fix the pre-existing bug as part of this phase, or create a NEW card in the next phase's backlog. Don't archive-and-forget. (2026-06-12: T2.8's qa found 2 pre-existing bugs in google-workspace; the right response was creating F3A-T2 (B1 fix) and F3A-T3 (B2 fix) as separate cards, not archiving T2.8.)

## Verification

After smoke tests pass AND install is done:

1. Run `diff` between `~/.hermes/skills/.../scripts/<api>.py` and `<workspace>/<api>.py` — must be identical.
2. Confirm backup file exists: `ls ~/.hermes/skills/<category>/<skill>/scripts/*.bak-pre-F<N>-*`
3. Update Kanban: mark QA card as `done` with note "GO validated by 3 smoke tests in production".

**GO outcome report template (2026-06-12 verified):**

The qa worker should produce a report with these sections. If any is missing, ask for it before closing the card:

| Section | Content |
|---|---|
| **Tests obligatorios (3/3 expected)** | Each test: command run, ID/message/event created, verification step that confirmed success |
| **Tests extra (any number, optional)** | Same format. Failures here don't block the phase, but get registered as backlog |
| **Diff summary** | Lines added / removed / modified between production and the latest backup. Regressions = 0 must be true. |
| **Bugs encontrados** | Severity-rated table (high/medium/low) with file:line references |
| **Recomendación** | One of: GO / GO condicional (with N bugs as new cards) / NO-GO (with the blocker reason) |

The orchestrator's job after reading this report:
- **GO** → `unblock` + `complete` the qa card, install patch in production
- **GO condicional** → `unblock` + `complete` the qa card, create new kanban cards for each bug, install patch in production
- **NO-GO** → `unblock` the qa card with reason "re-opening for fix", create a code-builder card to address the blocker, do NOT install

## Related

- Skill `devops/hermes-orchestrator-system/references/kanban-cli-quirks.md` — multi-fase orchestration, AND the **`code-reviewer`/`qa` self-block with `review-required`** quirk that explains how the orchestrator closes a smoke-test card (sequence: `show` → `unblock` → `complete`).
- Skill `devops/kanban-orchestrator` — the orchestrator playbook that references this skill in its T4 step
- Skill `productivity/google-workspace` — the skill this rule was born from (2026-06-12)
- Reference: `references/2026-06-12-calendar-list-bug.md` — full transcript of the bug that motivated this skill (calendar list 400, orderBy+singleEvents=False)
- Reference: `references/orchestrator-close-out-recipe.md` — reusable recipe for closing N review-required cards at the end of a multi-phase kanban run (the 3-command sequence `show` → `unblock` → `complete`, anti-patterns, checklist)
- Skill **`devops/playwright-ui-qa`** — the *UI twin* of this skill. Where this one validates skills that touch external APIs (Google, GitHub, AWS), `playwright-ui-qa` validates skills that touch UIs (any web frontend, dashboard, HTML form, chart, etc.) by running 10 mandatory visual checks with Playwright + `vision_analyze`. Same orchestrator role, different test surface. Both exist because the enjambre's other layers (test-writer, code-reviewer, qa lógica) have the same blind spots: they don't open a browser and they don't see what a user sees. When closing a card that touched a UI feature, ask "did qa-visual run the 10 checks?" in addition to "did qa run the 3 smoke tests?"
- Workspace file: `/home/mentoria/workspace/hermes-jesus-main/LEcciones.md` — the maintainer's chapter on this lesson (section "2026-06-12 — Bug orderBy + singleEvents=False"), including the explanation of why mocks don't catch flag-combination bugs.
- MEMORY: "Lección operativa crítica" entries about QA + production install
