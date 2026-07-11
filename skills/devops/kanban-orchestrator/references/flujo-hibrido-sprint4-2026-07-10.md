# Flujo Híbrido Sprint 4+ — Referencia rápida

**Origen:** 2026-07-10 — Lecciones Sprint 3
**Documento maestro:** `~/workspace/Estudio MOA/portal-content-audit-2026-07-08/lecciones_orquestacion_sprint3.md`
**Diseño completo:** `meta-orquestador-v2` / Paso 11

## ¿Qué cambió en el flujo del strategist?

**ANTES:** strategist usaba `kanban_create` directamente para crear cada card, luego linkeaba padres, y M3 debía recordar crear el cron de seguimiento y verificar duplicados.

**AHORA:** strategist escribe el plan en Markdown (NADA de SQL, NADA de kanban_create), invoca un script determinista que hace todo.

## Pipeline de lanzamiento

```bash
# 1. Strategist diseña waves y escribe plan en Markdown
#    Formato: YAML frontmatter o viñetas con patrón:
#    - TXX - Título - assignee [depende de TYY]

# 2. Strategist invoca el launcher (ÚLTIMO PASO)
python3 ~/.hermes/scripts/sprint-launcher.py --plan 02_plan_sprint_N.md

# 3. Verificar resultado
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, title, status FROM tasks WHERE title LIKE 'W%'"
```

## Anti-patrón crítico

**NO delegar tareas de sistema (SQL, JSON) a otro LLM.** Si el strategist usa `kanban_create` manual, va a cometer el mismo error que M3: olvidar pasos, confundir asignees, romper dependencias. El script `sprint-launcher.py` es la única fuente de verdad para crear cards del sprint.

Ver `meta-orquestador-v2` Paso 11, sección "Pitfall crítico: Delegar tareas de sistema a otro LLM no es una solución".
