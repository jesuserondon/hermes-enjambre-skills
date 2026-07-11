# Profile Commands Reference

## What a profile is

A profile is a named agent configuration: model + toolsets + skills + optional env. Profiles are isolated — different profiles have different system prompts, different tool access, and (if you set tenant) different memory. The Kanban dispatcher uses profile names as `assignee`.

## Listing and creating

```bash
hermes profile list
# ──────────────────────────────────────────────
#  Profile       Model                   Tools
# ──────────────────────────────────────────────
#  default       minimax/minimax-m3      all
#  coder         minimax/minimax-m3      terminal,file,github
#  researcher    minimax/minimax-m3      web,browser,search
# ──────────────────────────────────────────────

# Create
hermes profile create coder \
  --model minimax/minimax-m3 \
  --toolsets terminal,file,github \
  --skills github-pr-workflow,github-code-review,python-debugpy

# Edit after creation
hermes -p coder skills add test-driven-development
hermes -p coder skills remove some-unused-skill
hermes -p coder model anthropic/claude-sonnet-4   # if you have OpenRouter
```

## Recommended starter profiles

### `coder` — code, deploy, devops
```bash
hermes profile create coder \
  --model minimax/minimax-m3 \
  --toolsets terminal,file,github,computer_use \
  --skills github-pr-workflow,github-code-review,github-issues,python-debugpy,node-inspect-debugger,test-driven-development,systematic-debugging,writing-plans,devops:kanban-worker
```

### `ops-monitor` — server, docker, backups
```bash
hermes profile create ops-monitor \
  --model minimax/minimax-m3 \
  --toolsets terminal,file \
  --skills devops:kanban-worker,software-development:systematic-debugging
```

### `researcher` — deep web research
```bash
hermes profile create researcher \
  --model minimax/minimax-m3 \
  --toolsets web,browser,search,vision \
  --skills arxiv,polymarket,blogwatcher,research:llm-wiki,media:youtube-content
```

### `content-creator` — copy, posts, scripts
```bash
hermes profile create content-creator \
  --model minimax/minimax-m3 \
  --toolsets web,image_gen,media,browser \
  --skills creative:humanizer,creative:ideation,media:youtube-content
```

### `data-analyst` — metrics, reports, BI
```bash
hermes profile create data-analyst \
  --model minimax/minimax-m3 \
  --toolsets terminal,file,web,computer_use \
  --skills data-science:jupyter-live-kernel,mlops:weights-and-biases,productivity:airtable,productivity:notion,productivity:google-workspace
```

## Testing a profile

```bash
# Quick smoke test
hermes -p coder "hola, dame un resumen de git en ~/proyecto"
hermes -p ops-monitor "estado del sistema: docker ps, df -h, free -h"
```

## Assigning to Kanban cards

```bash
hermes kanban create "implement feature X" --assignee coder
hermes kanban create "investigate topic Y" --assignee researcher
```

**Critical:** the dispatcher silently drops cards assigned to unknown profiles. The card sits in `ready` forever. Always verify with `hermes profile list` before assigning.

## Profile-scoped memory

If you want a profile to have its own memory (separate from `default`):

```bash
# Memory files are at ~/.hermes/memories/<profile>/USER.md and MEMORY.md
# The system auto-creates the directory on first run
hermes -p coder "remember: this profile owns the payments service"
```

The tenant flag is the cleaner way for multi-project setups, but per-profile memory works for solo use.

## Deleting a profile

```bash
hermes profile remove coder   # asks for confirmation
```

Removing a profile does NOT delete its Kanban cards, but they will become un-dispatchable. Either reassign them first (`hermes kanban reassign <id> <other-profile>`) or archive them.
