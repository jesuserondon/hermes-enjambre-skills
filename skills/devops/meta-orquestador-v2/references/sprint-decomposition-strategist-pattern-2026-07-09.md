# Patrón Strategist — Descomposición operativa con cards directas (2026-07-09)

## Caso de origen: Sprint 3 — Portal IA Deep Research (T18-T26)

### El antiguo flujo (NO repetir)
1. M3 crea card para strategist con body de requerimientos
2. Strategist analiza y escribe `plan_sprintN_waves.md`
3. Strategist se bloquea con `review-required`
4. M3 lee el plan y crea cards individuales para code-builder/reviewer/test-writer/qa
5. M3 enlaza dependencias con `kanban link`

**Problema**: paso 4-5 son trabajo manual de M3 que el strategist puede hacer directamente.

### El nuevo flujo (implementado en Sprint 3)
1. M3 crea card para strategist con body completo (requerimientos + archivos a leer + formato de output esperado)
2. **Strategist lee, descompone Y crea las cards directamente** usando `kanban_create` + `kanban_link`
3. Strategist completa su card con un comentario detallado listando todas las cards creadas
4. **M3 verifica**: recorre las cards, confirma DAG con `task_links`, verifica que no falten
5. El dispatcher lanza las cards automáticamente (Wave 1 pasa a `ready` → `running`)

**Ventajas**:
- Elimina el trabajo manual de M3 de crear N cards una por una
- El strategist conoce mejor las dependencias (él las diseñó)
- Las cards están listas para el dispatcher inmediatamente
- El tiempo de "plan → ejecución" baja de ~15 min a ~2 min

### Cómo se implementó en la card del strategist

Body de la card FASE 0 incluía:
- Lista literal de archivos a leer
- Tareas T18-T26 con descripciones
- Formato de output esperado (`plan_sprint3_waves.md`)
- **Regla**: "Crea las cards directamente usando kanban_create y kanban_link"

### Resultado
- 15 cards creadas en 4 waves
- 13 task_links estableciendo DAG secuencial
- Wave 1 (2 code-builder cards) en `running` a los 2 min de creadas
- Tiempo total strategist: ~22 min (lectura + descomposición + creación + verificación)

### Pitfall: Cards duplicadas
Durante Sprint 3 aparecieron **dos cards con el mismo título** para W2-CB:
- `t_a1bd8295` (original, creada por strategist)
- `t_2831c8a3` (duplicada, creada por re-despacho automático)

La original se auto-completó como "DUPLICATE" al detectar que la segunda ya estaba running.

**Detección**:
```sql
SELECT title, COUNT(*) FROM tasks WHERE title LIKE 'W%' GROUP BY title HAVING COUNT(*) > 1
```

**Resolución**: identificar la card real (con commit SHA en events `completed`), archivar la duplicada.

### Pitfall: Reviewer prematuro
code-reviewer puede spawnearse y emitir "no hay cambios" **antes** de que code-builder haya escrito código en el repo (el worker aún está analizando).

**Prevención**: antes de emitir "código faltante", verificar si el worker parent (`task_links.parent_id`) aún está `running` con PID vivo.

**Recovery**: unblock el review, esperar a que el worker complete (haga commit), re-ejecutar.
