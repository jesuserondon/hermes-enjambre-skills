# R37 — Single-card skill sync (2026-06-21)

## Contexto y origen

Card `t_9b03da69` (plan A9 remediación) creada 2026-06-21 03:38 VE con `--skill "multi-phase-orchestrator" --skill "agent-discipline" --skill "kanban-orchestrator"` para profile `strategist`. Las 3 skills vivían en `~/.hermes/skills/devops/` pero NO en `~/.hermes/profiles/strategist/skills/devops/`.

El dispatcher de Hermes valida `--skill` desde el directorio del profile destino, NO desde el global. Si la skill no está allí, el worker spawnea con `ValueError: Unknown skill(s)` y muere inmediatamente (R29, issue Hermes #44675).

**Lección**: el agente (M3) NO verificó el directorio del profile destino antes de crear la card. Tuve que hacer `cp -r` manual post-creación como preflight, lo cual funcionó porque la card aún estaba en `ready` (sin worker vivo). Si la card ya hubiera spawneado, habría muerto.

## Receta operativa (Nivel 0/1, sin OK)

```bash
# 1. Listar skills del profile destino
ls ~/.hermes/profiles/<assignee>/skills/devops/ 2>/dev/null

# 2. Para cada skill custom, sincronizar
for SKILL in <skill1> <skill2> <skill3>; do
  if [ ! -d ~/.hermes/profiles/<assignee>/skills/devops/$SKILL ]; then
    cp -r ~/.hermes/skills/devops/$SKILL ~/.hermes/profiles/<assignee>/skills/devops/
    echo "synced: $SKILL → profile <assignee>"
  fi
done

# 3. Verificar preflight
~/.hermes/bin/kanban-preflight.py --assignee <assignee> --skill <skill1>,<skill2>,<skill3> --strict
```

## Variantes

- **Sprint multi-card** (≥3 cards): sincronizar UNA VEZ al inicio del sprint, NO por cada card. La receta anterior es para single-card work (planning, audit, ad-hoc).
- **Default seguro universal** (sprints largos): incluir `agent-discipline` + `kanban-worker` en `--skill` de TODAS las cards, ambas siempre sincronizadas al inicio. (Ya implementado en sesiones previas 2026-06-18.)
- **Verificación post-spawn**: si la card muere a <5s con `ValueError: Unknown skill(s)`, aplicar R29 (no promover, NO reintentar, parchear skill al profile + reasignar).

## Coste de saltarse R37

- Card muere a <5s con `ValueError: Unknown skill(s)` en el log
- 1-3 min de waste de dispatcher
- Si el cron LLM-pulse está activo, puede enviar notificación confusa a Telegram

## Tiempo de sync

~2-5 segundos para 3-5 skills (`cp -r` es rápido, las skills son archivos pequeños).

## Cuándo NO aplicar R37

- Card SIN `--skill` custom → no requiere sync
- Card con `--skill` ya en el profile destino → no requiere sync (verificar con `ls` primero)
- Sincronización masiva (crear 5+ skills en 5+ profiles) → usar `scripts/sync-skills-to-profile.sh` con flag `--all`

## Referencias cruzadas

- **R29**: skill inválida mata worker (Hermes #44675)
- **R18**: dual-user worker pattern (también implica skill location awareness)
- **R31 procedimiento canónico**: paso 2.3 expandido para incluir skill sync
