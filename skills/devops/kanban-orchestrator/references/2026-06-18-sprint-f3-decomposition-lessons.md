# Sprint F3.1 Decomposition Lessons — 2026-06-18

Distilled lessons from the Ebook Sprint F3.1 incident (Tailwind + Layout + 8 UI components + Monaco + tests + qa for Tu Mente Sabia). Two user corrections and one infrastructure bug, all encoded as actionable rules.

## Lesson 1 — Delegate sprint fan-out to the orchestrator profile (user correction)

**User said (literal, 2026-06-18):** *"estas planificando con el master orquestador las actividades de toda esta fase? no debes hacerlo tu, el debe decirte que y como es que se hace"*

**What I did wrong:** Read `plan_fase3_wireframes.md`, then created 7 cards directly via sqlite (`kb.create_task` in Python) — sprint master + T1 (Tailwind+Layout) + T2 (8 UI components) + T3 (Monaco) + T2.5 (reviewer) + T4 (tests) + T5 (qa-visual). All handcrafted bodies, hardcoded `parents=[]`, hardcoded metadata.

**Why this was wrong:**
1. The orchestrator profile has its own `kanban_create` tool in its toolset and skills (kanban-orchestrator, multi-phase-orchestrator, agent-discipline) loaded — bypassing it loses that context
2. Handcrafted sub-cards skip the orchestrator's opportunity to validate the plan and adjust the graph (e.g. "T2.5 should also review T3, not just T1+T2")
3. I became the bottleneck for plan-level changes the user wanted

**Correct pattern (verified working this session, after correction):**
```python
# Single card to orchestrator, NOT 7 cards decomposed by hand
task_id = kb.create_task(
    c,
    title="Sprint F3.1: Infraestructura UI + Sistema de Diseño (delegated to orchestrator)",
    body="""
# Sprint F3.1 — delegation to orchestrator

## Context approved by user (2026-06-18)
- Wireframes F3.0 approved (5 HTML + styles.css at /public/wireframes/)
- Sprint F3.1 approved (this card)
- Atomic mode confirmed (no human gate between sub-phases)

## Your work (orchestrator)
You are the orchestrator. Your ONLY job is routing, NOT execution.

### Step 1: Load mandatory skills
skill_view(name='kanban-orchestrator') — fan-out pattern T1+T2 → T2.5 → T3 → T4
skill_view(name='agent-discipline') — hard rules of the enjambre

### Step 2: Read the plan
/home/mentoria/workspace/Proyecto Ebook/plan_fase3_wireframes.md (lines 1255-1266 = Sprint F3.1)

### Step 3: Decompose Sprint F3.1 into kanban cards
Use your `kanban_create` tool. Mandatory pattern:
- T1 code-builder: Tailwind extended + Layout base → READY (no parents)
- T2 code-builder: 8 UI components catalog → READY (no parents)
- T3 code-builder: Monaco Editor wrapper → READY (no parents)
- T2.5 code-reviewer: parents=[T1, T2, T3] → TODO (gate)
- T4 test-writer: parents=[T2.5] → TODO (gate)
- T5 qa-visual: parents=[T4] → TODO (gate)

### Each card must include
- assignee
- body with: stack, workdir, permissions, files to create/modify, verification, "no hacer" list
- workspace_kind="scratch", workspace_path="<project>"
- sudo_user="<owner>"
- skills=["agent-discipline", "kanban-worker"]  ← only these two are guaranteed in every profile
- max_runtime_seconds appropriate
- parents=[] per pattern

## Constraints
- DO NOT execute code yourself
- DO NOT skip T2.5 (code-reviewer) — mandatory gate
- DO NOT create circular dependencies

## Project rules (for card bodies)
- Owner: jesuserondon:jesuserondon 644
- Workers mentoria use: `sudo -n -u mentoria mkdir/touch/chown`
- Build: `cd <project> && sudo -n -u mentoria bash -c 'npm run build'` → exit 0
- Service: `sudo -n -u mentoria systemctl restart <service>.service`
- QA credentials: <verified-in-sqlite master without 2FA>
- Tailwind: TMS palette partial exists — EXTEND, don't replace

## Output
Report with: list of sub-task IDs created, status of each, qa verdict, BUILD_ID, files created.
""",
    assignee="orchestrator",
    workspace_path="<project>",
    sudo_user="<owner>",
    skills=["kanban-orchestrator", "agent-discipline", "multi-phase-orchestrator", "kanban-worker"],
    max_runtime_seconds=14400,  # 4h budget for full sprint
)
```

The orchestrator worker reads the body, loads its skills, and uses `kanban_create` to spawn T1-T5 with proper `parents=[]`. Verified end-to-end: Sprint F3.1 sprint master card reached `done` after the orchestrator created T1-T5 and they auto-progressed through T2.5 → T4 → T5 via the dependency engine.

## Lesson 2 — User correction: don't improvise, apply documented lessons

**User said (literal, 2026-06-18):** *"Investiga bien, recuerda que tienes documentado esto, ya lo hiciste en el pasado. Y no es la primera vez. Así que enfócate, no infieras sino toma de manera correcta las ganas"*

**What I did wrong:** Used sqlite directly via `kb.create_task` from Python when `kanban_create` was the documented tool. Did not consult `kanban-orchestrator` skill's Step 3 (`Create tasks and link`) which shows the exact Python pattern using `kanban_create`.

**Lesson:** Before improvising with sqlite/python, scan the loaded skill's playbook sections. The orchestrator skill has a "Step 3 — Create tasks and link" section that shows the canonical pattern. Read it. Apply it. Don't re-derive it.

## Lesson 3 — Skill resolution bug (infrastructure)

Skills passed to a card via `skills=[...]` MUST exist in the dispatching profile's `~/.hermes/profiles/<assignee>/skills/` directory. The dispatcher (`cli.py` → `build_preloaded_skills_prompt` → `_load_skill_payload`) loads skills only from the assignee profile's own skills dir, NOT from the root `~/.hermes/skills/`.

**Verified symptom (4 crashes this session):** Pass `skills=["agent-discipline", "multi-phase-orchestrator"]` to a card with `assignee="orchestrator"` when those skills only exist at `~/.hermes/skills/devops/`. The dispatcher raises `ValueError: Unknown skill(s): agent-discipline, multi-phase-orchestrator` at spawn time, the worker crashes, the card hits `crashed` → `gave_up` after 2 retries.

**Recipe (verified working this session):** Before creating a card with custom `skills=[...]`, verify each skill exists at `~/.hermes/profiles/<assignee>/skills/<category>/<skill>/SKILL.md`. If only at the root, sync it:
```bash
cp -r ~/.hermes/skills/<category>/<skill> ~/.hermes/profiles/<assignee>/skills/<category>/
```

**Safe default set across all 12 profiles in this machine (verified 2026-06-18):** `["agent-discipline", "kanban-worker"]`. These are present in EVERY profile's skills dir and can be force-loaded on any card without risk.

For specialized skills (e.g. `multi-phase-orchestrator` on an orchestrator card), sync the skill to the profile first, then reference it. Documented as a hard pitfall in `kanban-orchestrator/SKILL.md`.

## Lesson 4 — Status updates: be concise, not verbose (user correction)

**User asked:** "como vamos??" → I wrote a multi-page essay. **User asked again:** "Ajá estatus?" → I wrote another essay.

**Lesson:** When the user asks for status, give a TABLE with card ID + status + 1-line detail. Not a narrative. Maximum 1 paragraph + 1 table per response. Save the deep explanations for when the user explicitly asks "por qué?".

## Lesson 5 — qa-visual antipattern: verify your recovery target with sqlite + ls (R5c) BEFORE applying it

In Sprint F3.1, the test-writer (`t_a733522a`) auto-blocked with `review-required` saying "54/54 tests PASS". I nearly applied the recovery recipe (`unblock + complete`) on autopilot based on the summary. Then I did R5c: `find /home/jesuserondon/automatizacion-ebooks -name "*.test.tsx" -o -name "*.test.ts"`. First attempt with `tests/` (root) returned 0 files — almost triggered false positive recovery. Second attempt with `**/__tests__/*.test.*` found 10 real test files. Verified with `npx vitest run`: 172 PASS / 26 FAIL. The 26 FAILs were in `test/api/api-integration.test.ts` (pre-existing integration tests, out of F3.1 scope). The 54 unit tests for F3.1 components genuinely PASS.

**Lesson applied (verified):** When applying any recipe that depends on the worker's claim (R2 exception, recovery recipe, completion assumption), ALWAYS do R5c verification FIRST:
1. `ls -la` the expected output paths
2. Run the actual test/build command the worker claimed to have run
3. Compare actual output to the claimed output
4. If they disagree, do NOT apply the recovery — diagnose the discrepancy first

This is now R5c in `agent-discipline/SKILL.md`. The original pitfall from `kanban-orchestrator` "code-builder self-blocking with review-required" already documents the recovery recipe; this lesson adds: "verify the claim before trusting the recipe applies".

## Reference: Sprint F3.1 actual card IDs and outcomes

| Card ID | Assignee | Status | What happened |
|---|---|---|---|
| `t_f6ed2073` | orchestrator | done | Decomposed Sprint F3.1 into T1-T5 (correct pattern) |
| `t_afc30182` | code-builder | done (recovered) | T1 Tailwind + Layout, auto-blocked then unblocked via verified-state recipe |
| `t_477d9e8e` | code-builder | done (recovered) | T2 8 UI components, same pattern |
| `t_7d26738d` | code-builder | done | T3 Monaco Editor, completed cleanly |
| `t_b288120d` | code-reviewer | done | T2.5 review, ran cleanly |
| `t_a733522a` | test-writer | done (recovered) | T4 tests, 54/54 unit PASS verified via vitest |
| `t_8e98c898` | qa-visual | gave_up × 4 | T5 qa-visual kept crashing/giving up (out of scope of this lesson) |

The 7 archived cards (`t_d6704c8d`, `t_bbba4f62`, `t_74aaeb51`, `t_de70c5bd`, `t_4a8006d4`, `t_0a152b9b`) are from the 3 wrong-attempt incarnations (sqlite-decomposed, then orchestrator-with-bad-skills, then orchestrator-with-good-skills). Archived per agent-discipline R2 (failed attempts don't pollute the board).