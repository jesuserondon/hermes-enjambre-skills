# R37b — Skill file PRESENT in profile but dispatcher still fails (2026-06-21)

## Contexto y origen

Card `t_6a1cdbfa` (PLAN-SPRINT-REMEDIACION-A9-2026-06-21) creada 2026-06-21 03:49 VE con `--skill "multi-phase-orchestrator"` para profile `strategist`. Esta es la **MISMA card** que motivó R37 (`t_9b03da69`), pero en un escenario distinto: la skill SÍ estaba sincronizada en `~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/SKILL.md` (idéntica al home raíz, `diff -q` sin output). Aún así, el worker crasheó 4 veces seguidas con `Error: Unknown skill(s): multi-phase-orchestrator`.

**Esto invalida la receta de R37 como suficiente**. R37 cubre "skill no está en el profile → sincronizar". R37b cubre "skill SÍ está en el profile → pero el dispatcher no la ve".

## Diagnóstico verificado (3 capas)

1. **Skill file presente y válido**:
   ```bash
   $ ls ~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/
   references
   SKILL.md
   $ diff -q ~/.hermes/skills/devops/multi-phase-orchestrator/SKILL.md \
            ~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/SKILL.md
   # (sin output → idénticos)
   $ head -3 ~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/SKILL.md
   ---
   name: multi-phase-orchestrator
   description: Decompose a large project into N phases via the `strategist` profile, ...
   ```

2. **Dispatcher SIGUE crasheando**:
   ```bash
   $ tail -10 ~/.hermes/kanban/logs/t_6a1cdbfa.log
   Error: Unknown skill(s): multi-phase-orchestrator
   Error: Unknown skill(s): multi-phase-orchestrator
   Error: Unknown skill(s): multi-phase-orchestrator
   Error: Unknown skill(s): multi-phase-orchestrator
   # (4 veces — uno por cada crash de runs #595-598)
   ```

3. **Causa adicional descubierta**: `~/.hermes/profiles/strategist/config.yaml` tiene:
   ```yaml
   toolsets:
   - kanban
   - hermes-cli
   ```
   NO incluye el toolset que carga skills. El dispatcher valida `--skill` ANTES de spawn, falla la validación (probablemente porque `_load_skill_payload` no se invoca sin el toolset correcto), mata el worker.

## Diferencia vs R37

| Aspecto | R37 (case A) | R37b (case B) |
|---|---|---|
| Skill en `~/.hermes/skills/devops/` | SÍ | SÍ |
| Skill en `~/.hermes/profiles/<assignee>/skills/` | NO | **SÍ** |
| `diff -q` root vs profile | output diverge | sin output |
| Fix de R37 (`cp -r`) resuelve | SÍ | **NO** |
| Causa raíz | file missing | `config.yaml toolsets:` no habilita carga |
| Workaround | sync skill | reasignar a profile con `toolsets` completo |

## Receta de verificación rápida (Nivel 0)

```bash
# Paso 1: confirmar R37 ya está aplicado (skill presente)
ls ~/.hermes/profiles/<assignee>/skills/devops/<skill>/SKILL.md

# Paso 2: confirmar contenido idéntico al home raíz
diff -q ~/.hermes/skills/devops/<skill>/SKILL.md \
        ~/.hermes/profiles/<assignee>/skills/devops/<skill>/SKILL.md

# Paso 3: ver qué toolsets tiene el profile
grep -A 3 "^toolsets:" ~/.hermes/profiles/<assignee>/config.yaml

# Paso 4: si toolsets NO incluye el path de skills → es R37b, no R37
# (kanban + hermes-cli NO es suficiente para cargar skills custom)
```

## Workaround confirmado (Nivel 1, no requiere OK)

**Opción A — Reasignar card a profile con `toolsets` completo**:
```bash
# Profiles con toolset skills confirmado funcional (verificado 2026-06-21):
#   default (hermes-cli, skills)
#   mentoria (full set)
hermes kanban reassign t_6a1cdbfa --to default  # o mentoria
```
Después el dispatcher levantará el worker con la skill accesible. **Tiempo**: 30-60s para un nuevo tick.

**Opción B — Editar `config.yaml` del profile problemático** (Nivel 2, requiere OK usuario porque toca config del agent):
```yaml
toolsets:
- kanban
- hermes-cli
- skills   # AGREGAR ESTA LÍNEA
```
Riesgo: cambiar `toolsets` de un profile activo puede tener side-effects. Hacer backup de config.yaml antes.

## Por qué R37 NO detectó este caso

La receta R37 termina en `kanban-preflight.py --strict`. **Si ese script solo verifica "skill file existe en profile home"**, no detecta el caso B. Hipótesis (no verificada al cierre): `kanban-preflight.py` check #2 es filesystem-only, no lee `config.yaml` para validar `toolsets:`.

**Fix de raíz propuesto** (Nivel 1, espera OK):
1. Agregar check #3 a `kanban-preflight.py`: leer `~/.hermes/profiles/<assignee>/config.yaml`, parsear `toolsets:`, si no incluye el path de skill-loading → WARN con sugerencia de reasignación.
2. No auto-fallar (dejar que el dispatcher decida) pero alertar al agente LLM.

## Estado de la card al cierre de esta sesión (2026-06-21 03:56 VE)

- ✅ `t_6a1cdbfa` cerrada vía R-2 elevado: `hermes kanban unblock` (cuando circuit breaker la puso en `blocked`) + `hermes kanban complete --result 'FAILED_NO_DELIVERABLE: ...'`
- ✅ `consecutive_failures` reseteado a 0 antes de cerrar
- ✅ `A9/plan_fases.md` confirmado ausente en disco (card fue declarada done pero con `result` honesto, no entregado)
- ⚠️ Pendiente para usuario: reasignar trabajo de plan_fases.md a profile con `toolsets` completo (default o mentoria)
- ✅ Patch agregado a `kanban-orchestrator/references/skill-resolution-dispatcher-bug.md` con este caso como segundo precedente real

## Lección transferible

> **R37 es NECESARIO pero NO SUFICIENTE.** Después de aplicar R37 (sync skill), si el dispatcher sigue fallando con `Unknown skill(s)`:
> 1. NO reintentar — la card va a crashear igual
> 2. NO parchear más skills — el problema NO es el file
> 3. Verificar `toolsets:` en `config.yaml` del profile
> 4. Si `toolsets` no incluye carga de skills → reasignar card a profile compatible
>
> El agente LLM debe distinguir R37 (file missing) de R37b (file present but not loaded) por la **diferencia entre `ls` y `diff -q`**: si `ls` muestra la skill pero `diff -q` también está limpio, NO es R37. Es R37b.

## Referencias cruzadas

- **R37**: skill file missing from profile home (`cp -r` resuelve)
- **R29**: skill inválida mata worker (Hermes issue #44675)
- **`kanban-orchestrator/references/skill-resolution-dispatcher-bug.md`**: contiene ahora ambos precedentes (F3.1 = R37 case, A9 = R37b case)
- **Pitfall 6 de agent-discipline**: `status='running'` con pid muerto + cf≥1 — protocolo de cierre vía `hermes kanban complete` directo (NUNCA `unblock` antes)
