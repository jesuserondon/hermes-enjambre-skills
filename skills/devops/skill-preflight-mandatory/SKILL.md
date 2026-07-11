---
name: skill-preflight-mandatory
description: "(pre-CREATE, no pre-DEPLOY) OBLIGATORIO ejecutar ANTES de crear cualquier kanban card con `--skills`. Skill resolution dispatcher valida contra `~/.hermes/profiles/<assignee>/skills/` NO contra bundle global. Si la skill no está en el profile, dispatcher falla con `Unknown skill(s)` y crashea el worker en <1s. Lección 2026-06-22 14:30 (incidente t_cd2dec44)."
tags: [kanban, preflight, validation, pre-create, R29]
version: 1.1.0
created: 2026-06-23
updated: 2026-06-23
author: MentorIA + Jesús Rondón
license: MIT
platforms: [linux, macos]
related_skills: [devops:validate-skill-in-production, devops:meta-orquestador-v2, devops:kanban-orchestrator]
metadata:
  hermes:
    tags: [kanban, preflight, validation, pre-create, R29]
    related_skills: [devops:validate-skill-in-production, devops:meta-orquestador-v2, devops:kanban-orchestrator]
---

# Skill Preflight — Obligatorio antes de cualquier kanban create con skills custom

> **Post-refactor 2026-06-23**: Esta skill es el **Paso 7** del procedimiento canonico (9 pasos) definido en `meta-orquestador-v2`. Antes de ejecutar el preflight, cargar `meta-orquestador-v2` para el diagnostico pre-accion completo (5 chequeos). El sistema post-refactor usa 4 handlers idempotentes (`on_sprint_closed`, `on_card_stuck`, `on_dispatcher_idle`, `on_memory_pressure`) que reaccionan a eventos Kanban — esta skill previene el crash de workers por skills invalidas (R29). Reglas SOUL P-16 (Sprint-Cerrado), P-17 (Reactividad-Cero), P-18 (Check-in-Usuario) gobiernan el sistema.

## Overview

Hermes Kanban dispatcher valida que las skills pasadas a `--skills` existan en el bundle del **profile del assignee**, NO en el bundle global `~/.hermes/skills/`.

Si la skill está en el bundle global pero NO en `~/.hermes/profiles/<assignee>/skills/<category>/<skill>/SKILL.md`, el worker crashea en <1s con:
```
Error: Unknown skill(s): <skill-name>
```

## Cuándo aplicar

**SIEMPRE** antes de `hermes kanban create ... --skills <list>`. Especialmente crítico cuando:
- Agregas una skill nueva al bundle (`~/.hermes/skills/`)
- Asignas un card a un profile que no ha corrido esa skill antes
- Usas skills fuera del set por defecto `["agent-discipline", "kanban-worker"]`

## Procedimiento (5 pasos)

### 1. Identifica assignee y skills del card

```bash
ASSIGNEE="strategist"
SKILLS="agent-discipline,kanban-worker,hermes-orchestrator-system"
```

### 2. Ejecuta preflight script

```bash
python3 ~/.hermes/scripts/kanban-preflight.py \
  --assignee "$ASSIGNEE" \
  --skills "$SKILLS" \
  --strict
```

**Si devuelve `✅ Skills válidas`:** procede al paso 4.
**Si devuelve `❌ Unknown skill` o `Missing skill`:** procede al paso 3.

### 3. Sincronizar skill al profile (si falla preflight)

**Orden correcto de búsqueda:**
```bash
# ¿Existe en el bundle global?
ls ~/.hermes/skills/*/hermes-orchestrator-system/SKILL.md 2>/dev/null

# ¿Existe en el profile del assignee?
ls ~/.hermes/profiles/$ASSIGNEE/skills/*/hermes-orchestrator-system/SKILL.md 2>/dev/null
```

**Si solo está en bundle global, copiar al profile:**
```bash
SKILL_NAME="hermes-orchestrator-system"
SKILL_CAT=$(dirname ~/.hermes/skills/*/$SKILL_NAME)
cp -r ~/.hermes/skills/$SKILL_CAT/$SKILL_NAME ~/.hermes/profiles/$ASSIGNEE/skills/$SKILL_CAT/
```

**Re-ejecutar preflight para confirmar:**
```bash
python3 ~/.hermes/scripts/kanban-preflight.py \
  --assignee "$ASSIGNEE" \
  --skills "$SKILLS" \
  --strict
```

### 4. Crear el card

```bash
hermes kanban create "..." --assignee "$ASSIGNEE" --skill X --skill Y ...
```

### 5. Si el worker crashea, debug

```bash
# Ver log específico del card
cat ~/.hermes/kanban/logs/<task_id>.log

# Verificar skills disponibles para ese profile
hermes skills list -p "$ASSIGNEE" | grep -E "<skill-name>"
```

## Lista de skills "raras" (no incluidas por defecto)

Estas skills NO están en `["agent-discipline", "kanban-worker"]` y requieren sincronización:

- `hermes-orchestrator-system` (devops) — solo en algunos profiles
- `multi-phase-orchestrator` (devops) — solo orchestrator/strategist
- `kanban-orchestrator` (devops) — solo orchestrator
- Cualquier skill custom de `~/.hermes/skills/custom/`

## Default seguro universal

Si NO estás seguro, usa solo:
```bash
--skill agent-discipline --skill kanban-worker
```

Estas 2 están en TODOS los profiles.

## Pitfalls

- **NO asumas que una skill nueva está en todos los profiles.** Siempre preflight.
- **NO uses el bundle global como referencia.** Solo el profile del assignee.
- **NO confíes en `hermes skills list`** sin filtro de profile — lista el bundle global.
- **Si sincronizas una skill, NO borres el original del bundle global.** Otros profiles la pueden necesitar.

## Related incidents

- **2026-06-22 14:30 VE** (t_cd2dec44): strategist crasheó 2x en <1s con `Unknown skill: hermes-orchestrator-system`. Skill estaba en bundle global pero no en `~/.hermes/profiles/strategist/skills/`. FIX: cp recursivo. Card se recuperó tras unblock.
- **2026-06-18** (R-lección Skill resolution dispatcher): orchestrator crasheó 4x con `Unknown skill(s): multi-phase-orchestrator`. Patrón idéntico.
- **2026-06-19** (incidente enjambre dormido): `playwright-ui-qa` UI-only skill pasada a code-builder → crashes silenciosos. Pitfall R29+R34.

## Skills relacionadas (post-refactor 2026-06-23)

- **`meta-orquestador-v2`** (`~/.hermes/skills/devops/meta-orquestador-v2/SKILL.md`): **Fuente unica del procedimiento canonico** post-refactor. Esta skill (skill-preflight-mandatory) es el Paso 7 de 9. Cargar siempre antes de operar el enjambre.
- **`agent-discipline`**: Reglas R1-R38. R29 (skill invalida mata worker al spawn) es la regla que origina esta skill. R29a documenta los gaps del wrapper `kanban-create-safe` (no en PATH, no soporta `--parent`, `--priority` es int).
- **`kanban-orchestrator`**: Playbook de descomposicion de tareas en cards Kanban.
- **`enjambre-autogestion`**: Umbrella operativa del enjambre — 4 handlers idempotentes (`on_sprint_closed`, `on_card_stuck`, `on_dispatcher_idle`, `on_memory_pressure`), scripts de auto-recovery, patron script-backed (P-17 Reactividad-Cero: prohibido crear cron para vigilar lo que ya tiene evento Kanban).
- **Reglas SOUL relevantes**: P-16 (Sprint-Cerrado — certificar contra `active_plan.json` antes de aceptar siguiente sprint), P-17 (Reactividad-Cero — handler idempotente > cron reactivo), P-18 (Check-in-Usuario — notificar al usuario si dispatcher idle >2h).