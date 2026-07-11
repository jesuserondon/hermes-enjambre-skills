# Atomic mode — cost/benefit analysis

> Reference for the multi-phase orchestrator's atomic mode decision.
> Verified 2026-06-17 with the Ebook Fase 2 cascade.

## What atomic mode means

In atomic mode, the orchestrator pre-creates ALL phases with `parents=[previous_phase]` so the dispatcher auto-promotes each phase when the previous one's QA returns `done`. The user gets ONE consolidated notification per phase instead of N notifications per T(N).x sub-task.

**Default mode (gated)**: orchestrator pauses after each phase, presents GO/NO-GO to user, waits for explicit OK before promoting the next phase.

**Atomic mode**: orchestrator runs end-to-end, notifies only at phase boundaries.

## When to choose atomic mode

Activate atomic mode if the user's prompt contains any of these signals:

- *"espero los resultados"* — explicit "I'm waiting for the results"
- *"no me preguntes"* / *"no me pastorees"* — explicit "don't check in with me"
- *"arranca todo"* / *"sigue tú"* — explicit "go do it"
- *"yo no quiero estar gestionando"* — explicit "I don't want to manage this"
- *"dame la fase completa, no deseo evaluar los parciales"* — explicit "don't break it into reviewable pieces"
- Multi-phase prompts where the user already approved the plan in a previous turn

The user must be EXPLICIT. Do not infer atomic mode from tone or implied preference. The trigger phrases are literal.

## Cost/benefit

**Cost of atomic mode:**
- The user has no visibility into sub-task boundaries. If T(N).3 fails hard, the user only finds out at the consolidated T(N).5 notification.
- The user cannot steer mid-phase. If T(N).2 produces output the user dislikes, they cannot intervene until T(N).5.
- The orchestrator must handle ALL mid-phase recovery interventions (e.g., the dual-user worker pattern in `kanban-orchestrator`) without asking the user for OK.

**Benefit of atomic mode:**
- The user is freed from 15+ "approve T(N).x?" pings per phase.
- Total wall clock for a 3-phase cascade drops by ~30% (no waiting for user OK between sub-tasks).
- The orchestrator's QA cascade runs cleanly without external interruption.

**Verified wall-clock comparison (2026-06-17, Ebook Fase 2):**

| Mode | Phase 1 (5 cards) | Phase 2 (5 cards) | Phase 3 (5 cards) | Total | User notifications |
|------|-------------------|-------------------|-------------------|-------|--------------------|
| Gated | ~50 min + 5 user OK waits (~5 min each) | ~50 min + 5 waits | ~50 min + 5 waits | ~190 min | 15+ |
| Atomic | ~50 min (no waits) | ~50 min | ~50 min | ~150 min | 3 (one per phase) |

The atomic mode saved ~40 minutes and 12 user notifications for the Ebook project. The user confirmed this was the preferred mode.

## When NOT to use atomic mode

**Gated mode is required when:**

- The user prompt implies iteration: *"iterate on the design until I like it"*, *"we'll review each step"*
- The phase includes irreversible side effects: deploying to production, sending real emails, posting to public APIs, deleting data
- The user has been burned by silent failures and explicitly asked for more visibility
- The project involves a dual-user topology where the orchestrator may need to intervene mid-flight (workers fail to write to the project's path) — gated mode gives the operator a chance to recover between sub-tasks
- The plan involves choices the user might want to change (e.g., "Phase 2 could use either Stripe or Paddle; let me see Phase 1 before deciding")

**When in doubt, use gated mode.** It's strictly safer; the only cost is the user's attention.

## Implementation checklist for atomic mode

When activating atomic mode in Step 2 of `multi-phase-orchestrator`:

1. **Confirm with the user once** in this turn: *"OK, modo atómico activado. Ejecuto Fase 1 → 2 → 3 sin pedirte OK entre fases. Te aviso solo al final de cada fase con GO/NO-GO. Si algo requiere tu decisión (seguridad, credencial faltante, side-effect irreversible), paro y pregunto."*
2. **In Step 3**, pre-create ALL phases with `parents=[<Phase N-1 orchestrator card>]` instead of leaving later phases in `scheduled`.
3. **Configure sub-task bodies to be quiet**: each T(N).x body should NOT include a "report when done" instruction that triggers an outbound message. The T(N).5 qa task is the only one that delivers the final summary.
4. **Plan recovery scripts ahead of time**: for projects with dual-user topology, pre-write `/tmp/finish_t<N>.sh` so the orchestrator can recover workers without re-asking the user.
5. **Set up the watchdogs**: ensure `kanban-completion-watcher` (cron `731af9f107ba`) and `kanban-intermediate-watcher` (cron `c59c5fd2d0e4`) are running, so the orchestrator gets notified of intermediate blockers.
6. **At the end of each phase**, send the user ONE consolidated message: phase name, GO/NO-GO, key metrics (X/Y tests, 0 regressions, etc.), what's next, ETA.

## Failure modes specific to atomic mode

**Mid-phase blocker that requires user decision (e.g., missing API key, irreversible deploy confirmation):** break atomic mode, ping the user with the specific decision needed. Resume atomic mode after the user responds.

**Worker times out and the orchestrator's recovery script also fails (e.g., sudo -n not configured):** break atomic mode, ping the user with the specific configuration gap. The user may need to grant sudo, install a dependency, or restart a service.

**QA finds regressions that the cascade missed:** break atomic mode, ping the user with the regression report. The user decides whether to fix-now (new card) or defer-to-Fase-N+1 (document as known debt).

**The plan needs adjustment mid-phase (e.g., a sub-task discovers the spec is wrong):** break atomic mode, ping the user with the proposed adjustment. Atomic mode resumes once the user confirms the change.

In all four cases, breaking atomic mode is justified because the user's "no me pastorees" directive implicitly includes "except when you genuinely need me". A well-functioning orchestrator uses this escape hatch sparingly (verified: 0 breakouts in the 2026-06-17 Ebook cascade).
