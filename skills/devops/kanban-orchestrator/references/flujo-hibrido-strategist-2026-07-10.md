# Flujo Híbrido para el Perfil Strategist — Sprint 4+

**Fecha:** 2026-07-10
**Contexto:** Lecciones del Sprint 3. El strategist YA NO usa `kanban_create` directamente para crear cards de sprint. En su lugar, usa el flujo híbrido: LLM planifica en Markdown, script determinista ejecuta.

---

## Regla de oro

| El LLM (strategist) SÍ hace | El LLM NO hace — lo hace el script |
|------------------------------|-------------------------------------|
| ✅ Diseñar waves y escribir el plan en Markdown | ❌ Escribir SQL directo a kanban.db |
| ✅ Decidir qué tareas van en cada wave | ❌ Editar jobs.json directamente |
| ✅ Invocar `python3 sprint-launcher.py --plan plan.md` | ❌ Recordar 5 pasos mecánicos |
| ✅ Razonar sobre dependencias entre tareas | ❌ Crear task_links a mano |

## Workflow del strategist

### Paso 1 — Planificar en Markdown

Crear el archivo `02_plan_sprint_N.md` en el workspace. El formato puede ser:

**Opción A — YAML frontmatter (recomendado por parseable):**
```markdown
---
sprint: 4
sprint_name: "Sprint 4: Infraestructura Enjambre"
waves:
  - name: W1
    tasks:
      - id: T27
        title: "Implementar sprint-launcher.py"
        assignee: code-builder
        depends_on: []
      - id: T28
        title: "Tests unitarios"
        assignee: test-writer
        depends_on: [T27]
---

# Sprint 4: Infraestructura Enjambre
...
```

**Opción B — Tablas Markdown:**
```markdown
## Wave 1: Scripts de infraestructura

| Card | Assignee | Time | Description | Parents |
|------|----------|------|-------------|---------|
| W1-CB | code-builder | 30m | Implementar sprint-launcher | |
| W1-QA | qa | 15m | Validar briefing visual | \Parents=[W1-CB]\
```

### Paso 2 — Ejecutar el launcher

Como último paso, ejecutar:

```bash
python3 ~/.hermes/scripts/sprint-launcher.py --plan 02_plan_sprint_N.md
```

El script responde:
- `OK: Sprint lanzado — 12 cards, 0 dups archivados, 0 crons reactivados` → ✅
- `ERROR: ...` → ❌ Revisar el plan, corregir y re-ejecutar (es idempotente)

### Paso 3 — Verificar

Confirmar que:
1. Las cards aparecen en kanban.db (`SELECT title FROM tasks WHERE title LIKE 'Sprint N: W%'`)
2. El cron de seguimiento se creó (`grep "Sprint N" ~/.hermes/cron/jobs.json`)
3. Los task_links existen (`SELECT * FROM task_links`)

---

## ⚠️ Anti-patrón crítico

NO usar `kanban_create` para crear las cards del sprint. El sprint-launcher.py lo hace por ti, de forma determinista, con 0 tokens de costo y 0 riesgo de error de sintaxis.

La tentación de "ya que estoy aquí, creo una card rápido con kanban_create" es el mismo patrón que causó los gaps del Sprint 3. Resistir. Escribir el plan.md y ejecutar el launcher.

---

## Referencias

- `meta-orquestador-v2` → Paso 11 (arquitectura completa de los 3 scripts)
- `enjambre-autogestion` → Scripts del Flujo Híbrido (operación de los scripts)
- Archivo de discusión: `~/workspace/Estudio MOA/portal-content-audit-2026-07-08/lecciones_orquestacion_sprint3.md`
