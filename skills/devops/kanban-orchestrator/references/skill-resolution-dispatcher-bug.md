# Skill Resolution Dispatcher Bug (2026-06-18, Sprint F3.1)

> **Skill-pitfall específico**: las skills pasadas a una card deben existir en el home del **profile del assignee**, NO en el home raíz `~/.hermes/skills/`. El dispatcher las valida contra `~/.hermes/profiles/<assignee>/skills/<cat>/<skill>/SKILL.md` al spawnear el worker, y falla con `ValueError: Unknown skill(s)` si no están.

## Síntoma exacto

**Log del dispatcher** (visible en `~/.hermes/kanban/logs/t_<card_id>.log`):
```
Error: Unknown skill(s): agent-discipline, multi-phase-orchestrator
```

**Consecuencia**: el worker crashes 2 veces seguidas → card queda en `gave_up` después del circuit breaker del dispatcher (default 2 retries).

**Patrón verificado**: 4 crashes consecutivos en Ebook Sprint F3.1 (2026-06-18) cuando creé `t_0a152b9b` con `assignee="orchestrator"` y `skills=["kanban-orchestrator", "agent-discipline", "multi-phase-orchestrator", "kanban-worker"]`. Las 2 últimas NO existían en `~/.hermes/profiles/orchestrator/skills/devops/`.

## Causa raíz técnica

El validador está en `cli.py:15850`:
```python
if missing_skills:
    missing_display = ", ".join(missing_skills)
    raise ValueError(f"Unknown skill(s): {missing_display}")
```

Y `build_preloaded_skills_prompt` (en `agent/skill_commands.py:479`) llama a `_load_skill_payload` para cada skill, que busca por:
1. Path absoluto bajo un trusted root (solo `SKILLS_DIR` raíz + external dirs)
2. **NO** busca en `~/.hermes/profiles/<assignee>/skills/` directamente — pero el dispatcher ejecuta el worker con `HERMES_HOME` apuntando al home del profile, así que `SKILLS_DIR` se resuelve a `~/.hermes/profiles/<assignee>/skills/` y todo lo que NO esté ahí es `Unknown skill`.

## Diagnóstico rápido

```bash
# 1. Verificar que la skill existe en el home raíz
ls ~/.hermes/skills/<cat>/<skill>/SKILL.md

# 2. Verificar que existe en el home del profile assignee
ls ~/.hermes/profiles/<assignee>/skills/<cat>/<skill>/SKILL.md

# 3. Si (1) SÍ pero (2) NO: la card va a fallar con Unknown skill
```

## Receta de fix (3 pasos)

```bash
# Paso 1: copiar la skill del home raíz al home del profile
cp -r ~/.hermes/skills/<cat>/<skill> ~/.hermes/profiles/<assignee>/skills/<cat>/

# Paso 2: verificar que la SKILL.md tiene frontmatter name consistente
head -10 ~/.hermes/profiles/<assignee>/skills/<cat>/<skill>/SKILL.md

# Paso 3: archivar la card rota y crear una nueva con skills que SÍ existan en el profile
cd /home/mentoria/.hermes/hermes-agent && python3 -c "
from hermes_cli import kanban_db as kb
c = kb.connect_closing()
with c:
    kb.archive_task(c, '<card_id_rota>')
    new_id = kb.create_task(c, title='...', assignee='<assignee>',
        skills=['<skill1>', '<skill2>'], ...)  # todas en el home del profile
    print(f'Nueva card: {new_id}')
"
```

## Set default seguro universal (verificado 2026-06-18)

Estas 2 skills existen en TODOS los 12 profiles del enjambre y se pueden pasar a cualquier card sin riesgo:

```python
skills=["agent-discipline", "kanban-worker"]
```

**Regla recomendada**: si necesitás una skill especializada (ej. `multi-phase-orchestrator` en un card orchestrator), sincronizala al home del profile **antes** de crear la card. No asumas que está.

## Verificación post-fix

Después de sincronizar skills y crear nueva card:

```bash
# 1. Esperar 60s (un tick del dispatcher)
sleep 60

# 2. Verificar que la card pasó de 'ready' a 'running' (no 'gave_up' ni 'crashed')
sqlite3 ~/.hermes/kanban.db "SELECT id, status, last_failure_error FROM tasks WHERE id='<card_id>'"

# 3. Si sigue 'ready' sin 'crashed': probablemente el dispatcher la recogió en este tick
# 4. Si 'running': perfecto, esperando resultado
# 5. Si 'gave_up' de nuevo: revisar log para otro error
tail -20 ~/.hermes/kanban/logs/t_<card_id>*.log
```

## Anti-patterns

- ❌ Asumir que `cp -r` desde `~/.hermes/skills/` a `~/.hermes/profiles/<assignee>/skills/` se hace solo. **NO se hace solo.**
- ❌ Pasar `skills=["multi-phase-orchestrator"]` al card orchestrator sin verificar que existe en el home del profile.
- ❌ Asumir que todas las skills que existen en `~/.hermes/skills/` raíz están en todos los profiles. **Cada profile tiene su propio subset.**
- ❌ Re-crear la card 5+ veces cambiando solo el formato de los skills (con prefijo `devops:`, sin prefijo, con mayúsculas). El problema NO es el formato, es que la skill no existe en el home del profile.

## Cuándo aplica

Aplica **siempre** que se cree una card con `assignee=<profile>` y `skills=[...]` que tenga skills distintas de `["agent-discipline", "kanban-worker"]`.

Aplica **especialmente** cuando:
- El assignee es un profile que no usaste recientemente (puede tener skills desincronizadas)
- La skill es nueva o fue creada recientemente en el home raíz
- El user acaba de agregar una skill nueva con `skill_manage(action='create')`

## Cross-reference

- `agent-discipline` R5 (verificar con evidencia antes de propagar) — esta receta es la versión aplicada a skills en lugar de credenciales.
- `multi-phase-orchestrator` Step 3 (kanban_create) — el body de la card es donde se pasan las skills; este bug es específico del side-effect de esa llamada.
- SKILL.md de `kanban-orchestrator` (pitfall "Skill name resolution...") — referencia corta agregada al body principal de la skill.

## Real-world precedent

**Ebook Sprint F3.1 (2026-06-18)**: creé `t_4a8006d4` con `assignee=orchestrator` y `skills=["devops:kanban-orchestrator", "devops:multi-phase-orchestrator", "devops:agent-discipline", "kanban-worker"]` (notar prefijo `devops:`). Crashes 2 veces con `Unknown skill(s)`. Luego creé `t_0a152b9b` sin prefijo `devops:`, mismo error, otros 2 crashes. **Causa real** (que descubrí revisando `~/.hermes/profiles/orchestrator/skills/devops/`): las 2 skills existían en el home raíz pero NO en el home del profile orchestrator. **Costo**: 4 crashes, ~5 min perdidos, 2 cards archivadas. **Fix**: `cp -r ~/.hermes/skills/devops/agent-discipline ~/.hermes/profiles/orchestrator/skills/devops/` + mismo para `multi-phase-orchestrator`. Creé `t_f6ed2073` con skills sincronizadas, dispatcher la recogió, status=running correctamente.

**Ebook Sprint A9 / t_6a1cdbfa (2026-06-21, cron-diagnosticado)**: caso DIFERENTE — la skill SÍ existía en `~/.hermes/profiles/strategist/skills/devops/multi-phase-orchestrator/SKILL.md` (idéntica al home raíz, diff -q sin output), pero el worker seguía crasheando con `Unknown skill(s)`. **Causa adicional descubierta**: el `config.yaml` del profile strategist tiene `toolsets: [kanban, hermes-cli]` — sin toolset que habilite carga de skills. El dispatcher valida la skill ANTES de spawn, falla validación, mata worker. **Lección**: además de sincronizar archivos, verificar `toolsets:` en `~/.hermes/profiles/<assignee>/config.yaml` incluya el path de carga de skills (probablemente falta `skills` o el dispatcher no respeta `toolsets` para skill resolution). **Estado**: card cerrada via R-2 (4 crashes consecutivos) sin deliverable (`A9/plan_fases.md` ausente). Reasignación pendiente a profile con toolset skills habilitado.
