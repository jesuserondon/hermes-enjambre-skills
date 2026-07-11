# OpenSpec — Overview & When to Adopt (research notes 2026-06-08)

Research notes only. **NOT installed.** Revisit when the project has 5+ recurring code tasks per day or when config drift becomes a problem.

## What it is

**OpenSpec** (`@fission-ai/openspec`, Fission-AI) is a spec-driven development (SDD) CLI for AI coding agents. NPM package, version 1.4.1 as of research date, published 5 days prior. **Gratis, open source, 15+ public projects use it.**

- GitHub: `github.com/Fission-AI/OpenSpec`
- npm: `npmjs.com/package/@fission-ai/openspec`
- Hermes Agent support added in commit `d79d3ef` (4 weeks before research date)
- Compatible with: Hermes Agent, Claude Code, Codex, Cursor, Copilot CLI, Antigravity, OpenClaw, +25 other tools (per `CommandAdapterRegistry`)

## What it does

Three core commands:

```bash
openspec init          # detect project, create spec structure, register agent adapter
openspec update        # refresh agent guidance after CLI upgrade
openspec validate --all  # pre-flight check: do all specs parse, are all expected changes tracked
```

In day-to-day use, you write a spec file (markdown with structured sections) per change. The agent reads the spec, makes the change, and the CLI validates that:

- Only the files listed in the spec were touched
- The diff matches the expected change
- The change is atomic (one PR / one commit worth of work)

## Why I considered it

The session of 2026-06-08 had a Kanban worker that edited `services.yaml` in 4 places when asked to edit 4 places — fine — but a different worker (also deepseek-v3.2) entered a 20-iteration read loop and never wrote. **Spec enforcement would have caught both classes of bug** by validating the diff against the spec.

## Why I did NOT install it

1. **The session's bug was `worker_timeout`, not spec ambiguity.** The fix was `dispatch_stale_timeout_seconds: 120`, not OpenSpec. Adding OpenSpec would have masked the real problem.
2. **It's a meta-tool.** It does not generate code or run anything. It validates AFTER the agent acts. The "agent does the right thing" problem has to be solved in the model or in the prompt; OpenSpec is a backstop.
3. **Adoption overhead.** Every project needs `openspec init` and a spec template. The user's current workflow is "ask the orchestrator to do X" — adding "write a spec first" is friction.
4. **No native integration with Hermes Kanban.** Hermes can call `hermes kanban create` with a body. OpenSpec would require either (a) wrapping each task with a spec, or (b) post-validating each task's diff. Neither is built-in.

## When to revisit

OpenSpec is worth installing when ANY of these is true:

- You're doing 5+ code-touching tasks per day through the orchestrator
- You have a config that MUST not be touched outside the spec (e.g. a production `services.yaml` with 30 services where an agent touching the wrong line causes an outage)
- You need a paper trail of "what was the agent supposed to do vs what it did" for compliance/audit reasons
- You're already using `@fission-ai/openspec` in a related project and want consistency

## Install command (if/when adopted)

```bash
npm install -g @fission-ai/openspec@latest
cd /path/to/project
openspec init      # interactive — pick "Hermes Agent" when prompted
openspec validate --all
```

Requires Node.js 20.19.0+ (Hermes host has 22.22.2, fine).

## Source quotes (verified at research time)

From the README: "Spec-driven development (SDD) for AI coding assistants. Refresh agent instructions. Run this inside each project to regenerate AI guidance and ensure the latest slash commands are active."

From DeepWiki: "Changes are isolated in separate directories, specifications use semantic delta operations for merging, and integration adapters support 25+ AI coding tools through a unified skills architecture."

From the install docs: "Requires Node.js 20.19.0 or higher. Install OpenSpec globally: `npm install -g @fission-ai/openspec@latest`."
