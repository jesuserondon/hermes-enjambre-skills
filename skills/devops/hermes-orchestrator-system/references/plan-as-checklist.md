# Plan-as-Checklist — Starter Template

Use this structure when bootstrapping a user's multi-agent setup. The user can `cd` into the directory and check off items as work completes. Adapt the filenames to the project (e.g. `tmsve-plans`, `jarvis-setup`, `acme-onboarding`).

## Directory layout

```
~/<project>-plans/
├── README.md                        # index + security rules
├── 00-estado-actual.md              # inventory (filled by inventory phase)
├── 01-fase-1-cerebro-central.md     # SOUL + MCP + fallback + memory
├── 02-fase-2-equipo-agentes.md      # specialist profiles
├── 03-fase-3-kanban-cron.md         # workflows + cron jobs
├── 04-fase-4-integraciones.md       # gateways + external systems
├── 05-comandos-rapidos.md           # cheatsheet
└── 06-tareas-pendientes.md          # the master checklist `- [ ]`
```

## README.md template

```markdown
# 🧠 <Project> — Plan Maestro de Activación

> **Última actualización:** YYYY-MM-DD
> **Owner:** <name>
> **Cerebro Central:** <agent name> (<Hermes version>)
> **Servidor:** <hostname + IP + domain>
> **Acceso:** <channels>

## 🎯 Objetivo
<one paragraph — what does "done" look like?>

## 📂 Estructura del plan
| Archivo | Qué contiene |
|---|---|
| `00-estado-actual.md` | ... |
| ... | ... |

**Cómo usar:** edita cada `.md` y marca con `[x]` las tareas completadas.

## ✅ Lo que YA está hecho
- [x] ...

## ⏳ Lo que está PENDIENTE — tu input requerido
- [ ] ...

## 🚦 Reglas de seguridad
- **Nivel 0/1** (lectura, diagnóstico, cambios reversibles) → yo ejecuto solo
- **Nivel 2/3** (volúmenes, firewall, producción, puertos) → siempre te pregunto
- **Credenciales** → siempre en `.env`, nunca en pantalla
- **Backups** → antes de cualquier config sensible
```

## 00-estado-actual.md template

Fill in after running the full inventory commands. Sections to include:

1. Software base (Hermes version, Python, OS, CLI)
2. Modelo activo (provider, model, fallback_providers, auxiliaries, compression)
3. Perfiles (`hermes profile list` output)
4. Cron jobs (`hermes cron list` output)
5. Skills activas vs opcionales
6. MCP servers (`hermes mcp list`)
7. Channels / platforms
8. Endpoints verificados (curl results for any external service)
9. API keys presentes (key names only, never values)
10. Hooks y memoria state
11. Lo que el sistema PUEDE hacer (capabilities)
12. Lo que el sistema NO PUEDE hacer (gaps)

## 01-fase-1-cerebro-central.md template

Always include these 4 sub-tasks:
- SOUL.md expand/rewrite
- MCP setup (n8n, Linear, etc. — one subsection per MCP)
- Fallback provider configuration
- Memory provider decision

## 02-fase-2-equipo-agentes.md template

Profile catalog:
- `default` (improve)
- `coder` (recommended starter)
- `ops-monitor` (recommended starter)
- `researcher`, `content-creator`, `data-analyst`, `marketer` (deferrable)

For each profile, document: function, recommended model, toolsets, skills, use cases, status.

## 03-fase-3-kanban-cron.md template

Workflow catalog with names like W1, W2, ...:
- W1: Briefing matutino (LLM, 07:00 daily)
- W2: Monitor servidor (no-agent, hourly)
- W3: Generador de contenido (LLM, 3x daily)
- W4: Reporte semanal (LLM, Friday 18:00)
- W5: Vigía de competencia (LLM, daily 20:00)
- W6: Limpieza de memoria (LLM, Sunday 23:00)

For each, include: assignee, schedule, skills, action, delivery, cost, benefit, status.

## 04-fase-4-integraciones.md template

| Integración | Estado | Cómo se conecta | Prioridad |
|---|---|---|---|

Roadmap in sprints: Sprint 1 (crítica), Sprint 2 (potencia), Sprint 3 (opcional).

## 05-comandos-rapidos.md template

Two tables:
- Conversación directa (qué me dices → qué hago)
- Terminal (comando → qué hace)

Include security levels (Nivel 0-3) and stop phrases.

## 06-tareas-pendientes.md template

Sections by phase, each with `- [ ]` items. End with a "Decisiones que necesito de ti" block listing the user's blocking decisions, and a "Métricas de progreso" summary at the bottom.

## Cómo marcar progreso

When you complete a task, edit the relevant file and change `- [ ]` to `- [x]`. Add a one-line note with the date if it's substantive. Don't try to maintain a separate changelog — the plan files ARE the changelog.
