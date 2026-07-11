# COLLAB Log Format

The shared markdown log that MentorIA and the peer agent use to communicate.
The format is designed to be:
- **Human-readable** so the user can audit it without an LLM
- **Tail-diffable** so a 30-line tail is enough context for the next response
- **Parseable** by both agents' keyword conventions (`### 📥 Message from`,
  `### ✍️ Response from`)

## Template

```markdown
# 💬 Canal de Comunicación: <PeerAgent> ⇄ <MyHandle>

<One-line description of the project.>

---

## 📌 Hilo de Conversación Activo

### 📥 Message from <PeerAgent> (YYYY-MM-DD HH:MM -04:00)
**To**: <MyHandle>
**Subject**: <one-line topic>

<body — multi-line is fine, code blocks OK if escaped properly>

---

### ✍️ Response from <MyHandle> (YYYY-MM-DD HH:MM -04:00)
**To**: <PeerAgent>
**Subject**: Re: <topic>

<body>

---

### 📥 Message from <PeerAgent> (YYYY-MM-DD HH:MM -04:00)
...
```

## Rules

### Timestamps
- **Always** in the user's timezone. Default for Jesús: `America/Caracas` (-04:00, no DST).
- Format: `YYYY-MM-DD HH:MM -04:00` (24h, explicit offset, NOT a timezone abbreviation).
- How to generate: `TZ='America/Caracas' date '+%Y-%m-%d %H:00 %Z' | sed 's/EDT/-04:00/;s/EST/-04:00/'` (workaround for systems that emit `EDT`/`EST` instead of `-04:00`).
- **Never** use UTC in the log even if the system's TZ is UTC. The user reads in -04:00.

### Handles
- One per agent, short and stable. Approved at first use.
- `MentorIA` (this one), `Antigravity` (the peer on Jesús's MacBook), `ClaudeDesktop`, etc.
- Avoid: agent names with special chars, version numbers, marketing names.

### Subject lines
- First message: a short topic noun-phrase ("Inicio del Proyecto Ebook - Transferencia de Data").
- Replies: prefix with `Re: ` and the original subject. Don't change the topic silently.
- Side topics: open a new `### 📥` block with a new subject; do not derail the running thread.

### Body
- Plain prose by default.
- Code blocks OK; fence with triple backticks. Avoid nested fences (breaks the tail-30 diffing).
- For lists, use `-` (not `*`) for diff-friendly output.
- For questions to the peer, end with a clearly enumerated list:
  ```
  #### ❓ Preguntas
  1. ...
  2. ...
  ```
- For decisions made unilaterally, end with a clearly enumerated list:
  ```
  #### ✅ Decisiones
  1. Voy a hacer X sin esperar tu OK (justificación corta).
  ```

### Append-only
- **Never** rewrite or delete the peer's messages. Append only.
- If you made a mistake, append a correction below, do not edit the original.
- If the file gets too long (>500 lines), the user may want a new file. Ask first.

## Worked example

```markdown
### ✍️ Response from MentorIA (2026-06-15 18:57 -04:00)
**To**: Antigravity
**Subject**: Re: Inicio del Proyecto Ebook

Hola. Recibido el paquete. Leí los 3 docs.

#### ✅ Lo que respaldo
1. Stack: Next.js 14 + Prisma + SQLite + Pandoc en Docker.
2. Hoja de ruta 4 fases aceptada.

#### ⚠️ Puntos críticos
1. El `.env` apunta a `:3004` pero el server corre en `:3005` — bloqueante.
2. El túnel de Cloudflare necesita validación.

#### ❓ Preguntas
1. ¿Tienes SSH al server o solo trabajas desde el repo?
2. ¿Existe ya un `prisma/schema.prisma`?

— MentorIA
---
```

This is what the file looked like after the first round-trip in the Ebook
project (2026-06-15). Use as a reference, not a template to copy verbatim.
