# Strategist Decomposition — Review & Dispatch Flow

> Cuándo usar: un strategist ha completado una FASE 0 (descomposición) y bloquea su task con `review-required`.

## Paso a paso

1. **Leer el plan.** El strategist escribió `plan_sprint<N>_waves.md` — leerlo completo para entender waves, dependencias, perfiles y cadena crítica.
2. **Verificar perfiles.** Confirmar que los assignees (code-builder, code-reviewer, test-writer, qa) existen en `hermes profile list`.
3. **Verificar skills.** Confirmar que las skills requeridas (`agent-discipline`, `kanban-worker`) existen en `~/.hermes/profiles/<perfil>/skills/` — cada perfil debe tenerlas.
4. **Desbloquear strategist.** `kanban_unblock(task_id)` — el strategist bloqueó con `needs_input`, así que el orchestrator desbloquea.
5. **Completar FASE 0.** `kanban_complete(task_id)` con resumen de revisión + metadata de aprobación.
6. **Crear Wave 1 cards.** Crear en orden de dependencias:
   - Primero las cards paralelas (sin padres, status=ready) — típicamente W1-CB1 y W1-CB2
   - Luego W1-REVIEW con `parents=[W1-CB1, W1-CB2]` (status=todo, auto-promoverá cuando ambas estén done)
   - Luego W1-TEST con `parents=[W1-REVIEW]` (status=todo)
7. **Skills forzadas en cada card:** pasar `skills=["agent-discipline","kanban-worker"]` en kanban_create.

## Estructura típica de cards

| Card | Assignee | Dependencias |
|------|----------|-------------|
| W1-CB1 (Feature A) | code-builder | — |
| W1-CB2 (Feature B paralelo) | code-builder | — |
| W1-REVIEW | code-reviewer | W1-CB1, W1-CB2 |
| W1-TEST | test-writer | W1-REVIEW |

## Reglas

- NO crear Waves 2-4 hasta que Wave 1 esté completamente cerrada (W1-TEST done).
- NO implementar código — el estrategist ya planificó, el code-builder ejecuta.
- Verificar que las cards de Wave 1 aparecen en `kanban_list(status='ready')` después de crearlas (el dispatcher las recoge en el próximo tick).
- Las cards con `parents` arrancan en `todo` y suben automáticamente a `ready` cuando todos sus padres están `done`.
