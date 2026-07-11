---
name: kanban-preflight-recipe
description: Recipe completo para validar skills antes de crear cards Kanban. Cubre Hermes issue #44675 (worker crashes silently con --skill inválida), la validación de 2 niveles (filesystem + semántica), el wrapper kanban-create-safe, y los exit codes. Cargar cuando MentorIA va a crear cards, cuando una card está en blocked por skill mismatch, o cuando se diseña un nuevo skill que podría asignarse a un profile.
type: reference
created: 2026-06-19
author: MentorIA (M3)
related_skills: devops/agent-discipline (R29, R34), devops/enjambre-autogestion, devops/hermes-orchestrator-system
---

# Kanban Preflight — Validación de Skills antes de Crear Cards

> **Origen**: 2026-06-19, "enjambre dormido 3h 39min". El bug sistemático de `--skill` inválida
> mató 5 workers code-builder en cascada. Causa raíz: el dispatcher de Hermes valida si la skill
> existe en el **bundle** (filesystem), pero NO valida si aplica semánticamente al profile destino.
> Una skill UI-only como `playwright-ui-qa` (existe en el bundle) pasada a un `code-builder`
> (profile que NO debe recibir UI-only skills) causa crash silencioso en <60s.

## El bug en detalle (Hermes issue #44675)

```
Síntoma:  task_runs.outcome='crashed', last_failure_error='pid XXX not alive'
Causa:    El worker arranca, intenta cargar --skills ['playwright-ui-qa'], falla porque esa
          skill no está configurada para el profile code-builder. Worker sale con exit 1
          sin llamar kanban_complete ni kanban_block.
Visible:  ❌ NO en task_runs.error (es protocolo violation, no error de runtime)
          ❌ NO en hermes logs (la verificación de skills sucede antes del prompt principal)
          ❌ NO en hermes skills list -p code-builder (porque playwright-ui-qa NO está listada)
          ✅ SÍ en worker stdout (si tienes suerte y lo lees a tiempo)
```

## Las 2 validaciones que el dispatcher NO hace

### Validación 1 — Filesystem: ¿la skill existe?

`hermes-agent/skills/<name>/SKILL.md` debe existir. **Pero OJO**: aunque exista, no significa que aplique al profile destino.

### Validación 2 — Semántica: ¿la skill aplica al profile destino?

Esto es lo que el dispatcher NO valida y la fuente del bug. Ejemplos de mismatch semántico:

| Skill (UI-only) | Profiles donde NO debe ir |
|---|---|
| `playwright-ui-qa` | `code-builder`, `code-reviewer`, `test-writer`, `qa` (funcional) |
| (cualquier skill de browser/UI testing) | workers de código puro |

| Skill (ops-only) | Profiles donde NO debe ir |
|---|---|
| `server-watchdog` | workers de código |
| `docker-watchdog` | workers de código |

## La solución: `kanban-preflight.py` + `kanban-create-safe`

### Modos de uso del preflight

```bash
# Modo 1: validar skills antes de crear card
python3 ~/.hermes/scripts/kanban-preflight.py \
  --skills "agent-discipline,playwright-ui-qa" \
  --assignee code-builder \
  --strict
# Exit 1 si hay problemas, 0 si OK

# Modo 2: validar una task existente en la BD
python3 ~/.hermes/scripts/kanban-preflight.py --validate-task t_abc12345
# Exit 2 si la task tiene skills inválidas

# Modo 3: listar skills disponibles (con filtro)
python3 ~/.hermes/scripts/kanban-preflight.py --list-available --filter "playwright"
# Muestra skills que matchean el filtro
```

### Wrapper CLI: `kanban-create-safe`

```bash
~/.hermes/bin/kanban-create-safe \
  --assignee code-builder \
  --skills "agent-discipline" \
  --title "T1: hacer X" \
  --body "..."
# Internamente: preflight --strict → hermes kanban create
# Si preflight falla, NO crea la card (exit 1)
```

## Recovery: card ya en `blocked` con skill inválida

Si encuentras una card que se atascó por este bug:

```bash
# 1. Limpiar las skills inválidas (deja solo agent-discipline, universal)
hermes kanban update t_XXXXX --skills '["agent-discipline"]'

# 2. Verificar con preflight
python3 ~/.hermes/scripts/kanban-preflight.py --validate-task t_XXXXX
# Debe decir: ✅ Task t_XXXXX (@code-builder) — skills válidas: ['agent-discipline']

# 3. Desbloquear (R11: después de cambiar config, unblock mismo turno)
hermes kanban unblock t_XXXXX

# 4. Verificar que el dispatcher la recoge en próximo tick (60s)
sqlite3 ~/.hermes/kanban/kanban.db "SELECT status FROM tasks WHERE id='t_XXXXX'"
# Debe pasar de 'ready' a 'in_progress' en <90s
```

## Smoke test (verificado 2026-06-19, 8/8 tests PASS)

```bash
# Test 1: skill UI-only pasada a code-builder (debe BLOQUEAR)
python3 ~/.hermes/scripts/kanban-preflight.py --skills "agent-discipline,playwright-ui-qa" --assignee code-builder --strict
# Esperado: exit 1, mensaje SEMÁNTICA: playwright-ui-qa es UI-only

# Test 2: skill UI-only pasada a qa-visual (debe PASAR)
python3 ~/.hermes/scripts/kanban-preflight.py --skills "agent-discipline,playwright-ui-qa" --assignee qa-visual --strict
# Esperado: exit 0

# Test 3: skill inexistente (debe BLOQUEAR)
python3 ~/.hermes/scripts/kanban-preflight.py --skills "fake-skill-xyz" --assignee code-builder --strict
# Esperado: exit 1, FALTANTES en el bundle

# Test 4: kanban-create-safe bloquea antes de crear card
~/.hermes/bin/kanban-create-safe --assignee code-builder --skills "agent-discipline,playwright-ui-qa" --title "TEST" --body "no debe crear"
# Esperado: exit 1, NO se crea la card
```

## Pitfalls descubiertos durante implementación

### Pitfall 1: `--list-available` sin `--filter` solo muestra los primeros 40

El output original era `[:40]` + "y N más", lo que ocultaba skills alfabéticamente posteriores a la posición 40 (ej: `playwright-ui-qa`, `kanban-orchestrator`). **Fix**: agregar `--filter SUBSTRING` para buscar skills por substring.

### Pitfall 2: validación inicial solo de filesystem aceptaba skills UI-only

El preflight v1 validaba solo "¿existe la skill en el bundle?". Como `playwright-ui-qa` SÍ existe, pasaba. **Fix**: agregar validación semántica Nivel 2 con sets `UI_ONLY_SKILLS` y `OPS_ONLY_SKILLS` por profile destino.

### Pitfall 3: el bug puede aparecer OTRA VEZ con cada nueva skill

Si se crea una nueva skill en una categoría que el preflight no conoce, el antipatrón regresa. **Mitigación**: revisar `UI_ONLY_SKILLS` y `OPS_ONLY_SKILLS` en `kanban-preflight.py` cada vez que se agrega una skill nueva al bundle.

## Comando canónico para crear cards (futuro)

```bash
# FORMA CORRECTA (la única autorizada por R34):
~/.hermes/bin/kanban-create-safe --assignee <profile> --skills "<skills>" --title "..." --body "..."

# FORMA PROHIBIDA (R34):
hermes kanban create --assignee <profile> --skills "<skills>" --title "..." --body "..."
# ↑ Esta forma bypasea el preflight. NO usar NUNCA.
```

## Referencias

- Hermes issue #44675: https://github.com/NousResearch/hermes-agent/issues/44675
- R29, R34 en `devops/agent-discipline`
- `devops/enjambre-autogestion` (R31 procedimiento canónico)