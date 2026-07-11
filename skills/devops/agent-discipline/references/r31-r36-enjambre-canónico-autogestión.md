---
name: r31-r36-enjambre-canónico-autogestión
description: Reglas R31-R36 del agent-discipline derivadas del incidente 2026-06-19 "enjambre dormido 3h 39min". Documentan el procedimiento canónico de enjambre, cron auto-reparador (no silbato sordo), memoria externa canónica en state/, preflight obligatorio antes de kanban create, auditoría sistémica (no fix puntual), e INDEX.md como recurso canónico para skill discoverability.
type: reference
created: 2026-06-19
author: MentorIA (M3) — tras pérdida de noche del usuario por cron jobs mudos + skill-inválida-mata-worker
applies_to: MentorIA en modo plenipotenciario + workers del enjambre
related_rules: R29 (skill-inválida-mata-worker), R30 (dispatch-via-gateway), R31-R36
related_skills: devops/enjambre-autogestion, devops/kanban-orchestrator, devops/multi-phase-orchestrator, autonomous-ai-agents/plenipotentiary-orchestrator
---

# Reglas R31-R36 — Enjambre Canónico y Autogestión

> **Origen**: 2026-06-19, 03:30–06:17 VE. El usuario perdió la noche (10pm → 1am → 3am → 6am)
> porque MentorIA diseñó 6+ cron jobs que detectaban workers muertos pero NO los reparaban,
> y un bug sistemático de `--skill` inválida (Hermes issue #44675) mató 5 workers en cascada.
> Resultado: 3h 39min sin actividad del enjambre, 6 cards en `todo` sin promover,
> 3 cards en `blocked` por circuit breaker disparado, y el usuario arreando manualmente.

## R31 (2026-06-19, "ENJAMBRE CANÓNICO")

**Trigger**: cuando el usuario diga "enjambre"/"workers"/"lanzar al kanban"/"fan-out"/"re-despierta el enjambre" o cualquier sinónimo, MentorIA DEBE seguir este flujo OBLIGATORIO sin saltarse pasos. Referencia canónica: `~/.hermes/skills/INDEX.md`.

### Paso 1 — Cargar skills (en este orden estricto)

1. `user-communication-rules`
2. `plenipotentiary-orchestrator`
3. `kanban-orchestrator`
4. `agent-discipline`
5. `multi-phase-orchestrator` (solo si proyecto >500 palabras o multi-fase)

### Paso 2 — Diagnóstico pre-acción (5 chequeos, TODOS deben pasar)

```bash
# 2.1 ¿Dispatcher vivo? (último tick <4min)
LAST=$(stat -c %Y ~/.hermes/kanban/watcher.log 2>/dev/null || echo 0)
[ $(( $(date +%s) - LAST )) -gt 240 ] && systemctl --user restart hermes-gateway

# 2.2 ¿Pending_notify drenado?
n=$(python3 -c "import json; print(len(json.load(open('$HOME/.hermes/kanban/watcher_state.json')).get('pending_notify',[])))" 2>/dev/null || echo 0)
[ "$n" -gt 0 ] && drenar y reportar ANTES de continuar

# 2.3 ¿Profile destino tiene las skills requeridas?
python3 ~/.hermes/scripts/kanban-preflight.py --skills "$SKILLS" --assignee "$ASSIGNEE" --strict

# 2.4 ¿Phase-gap si es multi-fase?
[ -f ~/.hermes/state/active_plan.json ] && bash ~/.hermes/scripts/enjambre-phase-guard.sh

# 2.5 ¿Drift memoria↔skills?
python3 ~/.hermes/scripts/skill-memory-sync.py --check
```

### Paso 3 — Acción

- Usar wrapper `kanban-create-safe` (NUNCA `hermes kanban create` directo).
- Validar `--skills` con `kanban-preflight.py` antes de cada card.
- Si multi-fase, verificar `active_plan.json` no tiene gaps.

### Paso 4 — Verificación post-acción (esperar 60-90s)

```bash
sqlite3 ~/.hermes/kanban/kanban.db "SELECT status, last_heartbeat_at FROM tasks WHERE id='$TASK_ID'"
# status debe ser 'ready' o 'in_progress'
# last_heartbeat_at debe ser <120s
```

### Paso 5 — Rollback si falla

| Estado | Acción |
|---|---|
| Worker crashea con skill inválida | fix skill en profile + `hermes kanban unblock $ID` |
| Worker crashea 3+ veces | `hermes kanban archive $ID` + abrir card de recovery |
| Watcher muerto | `systemctl --user restart hermes-gateway` |
| Fase saltada detectada | `enjambre-phase-guard.sh` ya bloqueó; revisar plan |

### Prohibiciones R31

- ❌ Improvisar skills (NO crear `agent-discipline-v2`, NO saltarse al orchestrator).
- ❌ Usar `hermes kanban create` sin preflight.
- ❌ Crear card si algún diagnóstico falla — REPARAR primero, crear después.
- ❌ Reportar al usuario "enjambre lanzado" sin verificar que las cards están `ready`/`in_progress` con heartbeats frescos.
- ❌ Crear daemon standalone (`hermes kanban daemon` está DEPRECATED — R30).

---

## R32 (2026-06-19, "CRON AUTO-REPARADOR, NO SILBATO SORDO")

**Principio**: cron jobs son **REPARADORES**, no solo detectores. Patrón obligatorio:

1. **Detectar** condición conocida.
2. **Auto-reparar** (Nivel 0/1) si es KNOWN recoverable.
3. **Alertar al usuario** SOLO si auto-repair falla o es ambiguo.
4. **Si todo OK y nada que reportar → stdout vacío → silencio productivo** (R12 ya cubre el silencio; R32 refuerza que `deliver: local` + output vacío es comportamiento CORRECTO).

### Antipatrón documentado (incidente 2026-06-19)

El agente diseñó 6+ cron jobs que escribían a log cuando detectaban workers muertos, pero NO los reparaban. El usuario perdió la noche (10pm → 1am → 3am → 6am) arreando manualmente.

**Lección operativa**: diseñar un cron que solo detecta es el equivalente a un sensor de incendio que graba en log cuando detecta fuego, en vez de llamar a los bomberos.

**Plantilla correcta**: `enjambre-stuck-detector.sh` debe hacer `hermes kanban unblock $ID` o `archive $ID` ANTES de notificar al usuario.

---

## R33 (2026-06-19, "MEMORIA EXTERNA CANÓNICA EN STATE/")

**Problema**: MEMORY.md tiene hard limit de 10000/10000 chars. Si se purga o se pierde, las reglas R1-R36 desaparecen del contexto del agente.

**Solución**: externalizar reglas y state files críticos a `~/.hermes/state/`. MEMORY.md solo guarda el **apuntador**.

### Cuándo aplicar R33

- **Reglas R1-R36+**: externalizadas a `~/.hermes/state/agent-discipline-rules.md`.
- **Plan de fases del proyecto**: `~/.hermes/state/active_plan.json` (impide saltos F2.2 → F3 sin notarlo).
- **Fingerprints de skills (checksums SHA256)**: `~/.hermes/state/skill-fingerprints.json`.

### Antipatrón documentado (2026-06-19)

`plan_fases.md` vivía en Drive/workspace, fuera del contexto del agente. Cuando MentorIA saltó de F2.2/F2.3 a F3 sin notarlo, no hubo alerta porque el state file no estaba en `~/.hermes/state/` que SÍ carga con cada turno.

**Regla**: state files críticos DEBEN vivir en `~/.hermes/state/` o `~/.hermes/skills/INDEX.md`, NO en Drive/workspace.

---

## R34 (2026-06-19, "PREFLIGHT OBLIGATORIO ANTES DE CREAR CARD KANBAN")

**Regla**: NUNCA ejecutar `hermes kanban create` directo. SIEMPRE usar wrapper `kanban-create-safe` que invoca `kanban-preflight.py --strict` antes.

### Bug sistemático (Hermes issue #44675)

Una task con `--skills ["playwright-ui-qa"]` (UI-only) asignada a `code-builder` causa crash silencioso del worker en <60s. El dispatcher marca la card como `blocked` con `last_failure_error: pid XXX not alive`, sin indicación de la causa raíz. Sin preflight, el mismo bug se repite cada vez que se crea una card.

### Validación de 2 niveles

- **Nivel 1 (filesystem)**: ¿la skill existe en el bundle de Hermes (`hermes-agent/skills/`)?
- **Nivel 2 (semántica)**: ¿la skill aplica al profile destino? UI-only skills (`playwright-ui-qa`) NUNCA deben ir a `code-builder`/`code-reviewer`/`test-writer`/`qa`. Ops-only skills (`server-watchdog`, `docker-watchdog`) NUNCA deben ir a workers de código.

### Herramientas canónicas R34

| Recurso | Path |
|---|---|
| Wrapper CLI | `~/.hermes/bin/kanban-create-safe` |
| Script de validación | `~/.hermes/scripts/kanban-preflight.py` |
| Modo `validate-task` | `python3 ~/.hermes/scripts/kanban-preflight.py --validate-task t_XXXXX` |
| Modo `list-available` | `python3 ~/.hermes/scripts/kanban-preflight.py --list-available --filter <substring>` |

### Exit codes

- `0` = OK
- `1` = skills inválidas (con `--strict`)
- `2` = task existente con skills inválidas (modo `--validate-task`)

---

## R35 (2026-06-19, "AUDITORÍA SISTÉMICA, NO FIX PUNTUAL")

**Principio**: cuando MentorIA arregla un bug en un profile/skill/config, DEBE correr `hermes-audit.py --rule <regla>` para detectar el MISMO bug en los otros 14 profiles antes de cerrar el turno.

### Antipatrón documentado (2026-06-18)

Bug de PORT mal configurado en qa-visual se arregló puntualmente. El mismo bug podía existir en orchestrator, code-builder, test-writer, qa (otros 4 profiles que también usaban ports). Sin herramienta de auditoría, los otros 4 profiles quedaron rotos hasta que el usuario los descubriera uno por uno.

### Reglas pre-canned en `hermes-audit.py`

| Rule ID | Descripción |
|---|---|
| `R29` | Skills referenciadas en body pero no aptas para el profile destino |
| `PORT_BIND` | Ports duplicados entre profiles |
| `CRON_STALE` | Cron jobs sin log fresco >1h |

### Patrón post-fix (canónico)

```
Fix puntual aplicado a qa-visual/config.yaml
  ↓
hermes-audit.py --rule PORT_BIND
  ↓
Encuentra 3 profiles más con el bug
  ↓
Fixes preventivos aplicados
  ↓
Resultado: N+3 profiles parcheados en lugar de 1
```

---

## R36 (2026-06-19, "INDEX.md CANÓNICO PARA SKILL DISCOVERABILITY")

**Problema**: el matcher semántico de Hermes por descripción de skill es probabilístico (~60% match). Cuando el usuario dice "enjambre", no hay garantía de cargar las 5 skills correctas.

**Solución**: defensa en 3 capas.

### Defensa en 3 capas R36

| Capa | Mecanismo | Garantía |
|---|---|---|
| **Capa 1** | Frontmatter keywords explícitas ("enjambre", "workers", "swarm", "fan-out", "lanza") en las 5 skills canónicas | Sube match de 60% → 95% |
| **Capa 2** | `~/.hermes/skills/INDEX.md` mapea triggers → skills en orden estricto | Recordatorio explícito |
| **Capa 3** | R31 procedimiento canónico como fail-safe | Garantiza el flujo si las 2 anteriores fallan |

### Skills canónicas que DEBEN tener keywords de trigger en frontmatter

1. `user-communication-rules`
2. `plenipotentiary-orchestrator`
3. `kanban-orchestrator`
4. `agent-discipline`
5. `multi-phase-orchestrator` (solo si proyecto >500 palabras o multi-fase)

### Regla de mantenimiento

Si una skill nueva entra al conjunto canónico: actualizar INDEX.md Y el frontmatter de las 5 skills en la misma sesión. Si solo una se actualiza, queda drift y el match falla.

---

## Resumen ejecutivo (1 minuto de lectura)

| Regla | Problema que resuelve | Acción canónica |
|---|---|---|
| **R31** | Carga inconsistente de skills al trigger "enjambre" | 5 pasos obligatorios (cargar → diagnosticar → actuar → verificar → rollback) |
| **R32** | Cron jobs son silbatos sordos | Detectar → auto-reparar → alertar solo si falla |
| **R33** | MEMORY.md 99% lleno, riesgo de pérdida | Externalizar a `~/.hermes/state/` |
| **R34** | Worker crash silencioso con `--skill` inválida | `kanban-create-safe` wrapper + preflight 2 niveles |
| **R35** | Fix puntual, no auditoría sistémica | `hermes-audit.py --rule X` post-fix |
| **R36** | INDEX.md ausente, match probabilístico | 3 capas (frontmatter + INDEX + R31) |

## Soporte

- `~/.hermes/skills/INDEX.md` — índice canónico de triggers → skills (R31, R36)
- `~/.hermes/scripts/kanban-preflight.py` — validación preflight (R34)
- `~/.hermes/scripts/hermes-audit.py` — auditoría sistémica (R35) [pendiente Fase 3]
- `~/.hermes/scripts/enjambre-*.sh` — 6 cron jobs auto-curativos (R32) [pendiente Fase 2]
- `~/.hermes/state/active_plan.json` — plan de fases (R33) [pendiente Fase 2]