# Orchestrator Close-Out Recipe — 2026-06-12 google-workspace Phase 2 + 2 Plus + 3A

## Context

This is a condensed transcript of how a single orchestrator session closed **13 kanban cards across 3 phases** of the google-workspace skill hardening. The pattern is reusable: any time the enjambre finishes a multi-phase skill work and the orchestrator has to close the cascade, this is the recipe.

## The cards closed in this session

### Phase 2 (5 cards, original F2 from the audit-first pattern)
| Card | Worker | Result |
|---|---|---|
| F2-T1 | researcher | 18 gaps audited in AUDIT.md |
| F2-T2 | code-builder | 9 gaps patched in google_api.py |
| F2-T2.5 | code-reviewer | APPROVED 8/10 |
| F2-T3 | test-writer | 40/40 pytest pass |
| F2-T4 | qa | GO based on pytest (Opción A, no smoke) |

### Phase 2 Plus (5 cards, the "today's lesson" cascade)
| Card | Worker | Result | Closing action |
|---|---|---|---|
| T2.7 | code-builder | RRULE validation + 4 docstrings applied | unblock + complete |
| T2.7-bis | code-reviewer | APPROVED 7/8 (minor: docstrings without Example) | unblock + complete |
| T2.5-bis | code-reviewer | NEEDS_FIX 7/8 (1 BLOCKER) | unblock + complete, document BLOCKER as F3A-T1 |
| T2.8 | qa | GO condicional, 3/3 smoke + 2 drive list OK + 1 recurrence fail | unblock + complete, create F3A-T2/T3 for B1/B2 |
| T2.9 | maintainer | skill validate-skill-in-production created + README + LEcciones.md | unblock + complete |

### Phase 3A (3 cards, the debt that surfaced today)
| Card | Worker | Result |
|---|---|---|
| F3A-T1 | test-writer | 2 regression tests for the orderBy+singleEvents bug + 2 minor header fixes, 28/28 pass |
| F3A-T2 | code-builder | B1 fix in gmail_reply (SENT messages use 'to' not 'from') |
| F3A-T3 | code-builder | B2 fix in calendar_create (adds timeZone when recurrence present) |

## The exact closing sequence used 4 times today

```bash
# 1. Inspect what the worker produced
hermes kanban show <card_id>

# 2. Read the worker's handoff comment
# (look for "Comments (N):" then "[date] <worker>: review-required handoff: ...")

# 3. Verify the actual artifacts exist
# (read files at the paths the worker claimed to have changed)

# 4. Unblock with your approval reason
hermes kanban unblock <card_id> --reason "orchestrator aprobó: <specific evidence you saw>"

# 5. Close the card
hermes kanban complete <card_id> --result "<one-line outcome>" --summary "<handoff for any dependent cards>"
```

## Key observations from the run

1. **All 4 review-required cards took the same closing path.** No special handling for "maintainer card" vs "code-reviewer card" vs "qa card" — the 3-command sequence works for all of them. The only thing that changes is the `--reason` text, which must cite the specific evidence the worker produced.

2. **The orchestrator was the SAME profile as the user's normal session (M3).** This worked because M3 is plenipotentiary — the user gave it full authority to make accept/reject calls on the enjambre's handoffs. If the orchestrator were a restricted profile (only routing, no closing power), the closing would need a separate "approver" profile.

3. **NEEDS_FIX ≠ failure.** T2.5-bis reported NEEDS_FIX 7/8 with 1 BLOCKER. The orchestrator closed it as done anyway, with the BLOCKER documented as a new card (F3A-T1) in the next phase. This is the "GO condicional" pattern from `validate-skill-in-production` — the worker's job is to surface the gap, the orchestrator's job is to decide whether to block the phase or proceed with new cards.

4. **NEEDS_FIX with `parents` complications is the trickiest case.** T2.5-bis was NEEDS_FIX but had a child (T2.5-bis's own review of stress tests). The orchestrator had to close T2.5-bis AND unblock the dependent review cards. Use `hermes kanban promote <id> --force` only if the parent is `blocked` (not `done`) AND the child is `todo`.

5. **The smoke test T2.8 was the highest-value card of the session.** It found 2 pre-existing bugs (B1, B2) that the entire pytest suite + 2 code-reviewer passes had missed. The skill `validate-skill-in-production` was born from this exact experience. The 3-smoke-test rule is NOT redundant with pytest — it catches a different class of bug (real-API interaction vs spec-compliance).

6. **The 13 cards closed in ~3 hours wall-clock time, with 0-1 cards running at a time after the first batch.** The dispatcher parallelizes initial T1/T2/T3 spawns (3 workers simultaneously), but the cascade after that is largely sequential because each phase gates the next.

## Anti-patterns observed in the same session

- **Going off-topic mid-cascade.** The user had to correct: "nos pusimos hable paja. Y no continuamos. Debemos terminar esto, antes se ir a todo lo de qa-visual." Lesson: when a multi-phase plan is in flight, do NOT divert into adjacent topics (like qa-visual design discussion) until the active phase is done. Either close the active phase first, or explicitly pause it and document the pause.

- **Inventing profile names that don't exist in the kanban roster.** The orchestrator almost assigned a card to a hypothetical `qa-visual` profile before the profile was created. Caught by the dispatcher's silent-drop behavior. Always run `hermes profile list` before creating cards with new assignees.

- **Premature promotion of blocked cards to done.** Cards in `blocked review-required` are NOT done — they're waiting for the orchestrator's accept/reject. Closing them via `complete` without first `unblock`-ing fails silently (no work done, no error). The right sequence is always: `show` → `unblock` → `complete`.

## Reusable closing checklist for any future multi-phase kanban run

When you (as orchestrator) face N review-required cards at the end of a multi-phase run:

- [ ] Run `hermes kanban list --status blocked` to see what's pending
- [ ] For each card: `hermes kanban show <id>` and read the handoff comment
- [ ] For each card: verify the artifacts the worker claimed to create (read the file, run the test, etc.)
- [ ] For each card: write a SPECIFIC `--reason` for the unblock that cites the evidence
- [ ] For each card: `unblock` then `complete` with a one-line `--result` and a `--summary` for downstream cards
- [ ] If any card surfaced a bug/gap: create new cards in the next phase's backlog
- [ ] If any card required a rollback or NO-GO: re-open a code-builder card for the fix, do NOT install in production
- [ ] Update `LEcciones.md` in the workspace with the new lessons from the cascade

## What this recipe does NOT cover

- The "active phase in progress" case (cards in `running` — those are still workers, not for closing)
- The "stuck card" case (workers crashed or self-blocked on real issues — use `kanban unblock` with a SPECIFIC non-review reason, not this recipe's 3-command sequence)
- The "user wants to override the orchestrator's decision" case (orchestrator accepts the worker's output, user disagrees — escalate to a new discussion, do not force-close)

See `references/2026-06-12-calendar-list-bug.md` for the bug that motivated the parent skill.
