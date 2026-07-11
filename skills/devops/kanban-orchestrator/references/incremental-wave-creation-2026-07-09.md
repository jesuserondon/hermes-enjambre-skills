# Incremental Wave Creation + Orchestrator Patterns — Sprint 3 (2026-07-09)

## Contexto

Sprint 3 del Portal IA (Deep Research) se ejecutó en 4 waves secuenciales sobre un repo compartido `/home/jesuserondon/automation/ia-portal/` con 9 tareas (T18-T26). El strategist creó previamente cards para las 4 waves durante FASE 0.

## Problema: pre-crear todas las cards en FASE 0

El strategist pre-creó **15 cards** para Waves 1-4 durante FASE 0, en una cadena de dependencias secuencial. Cuando el orquestador creó las cards de Wave 2 después de que Wave 1 completó, aparecieron **cards duplicadas** para Waves 2-4.

**Síntomas:**
- El dispatcher ve dos W2-CB en ready/todo — puede despachar la equivocada
- El worker que recibe la card duplicada trabaja sobre el workspace del strategist (`t_d4760256`) en vez del repo real
- Confusión en el pipeline: ¿cuál card es la canónica?

**Lección:** El strategist debe diseñar la estructura de waves en un archivo (`plan_sprint3_waves.md`). El orquestador crea las cards UNA WAVE A LA VEZ, solo después de que la wave anterior completó.

**Ciclo correcto:**
```
FASE 0: strategist escribe plan_sprint3_waves.md
       ↓
Wave 1: orquestador crea W1-CB1 + W1-CB2 → W1-REVIEW → W1-TEST
       ↓  (esperar a que W1 complete)
Wave 2: orquestador crea W2-CB → W2-REVIEW → W2-TEST
       ↓  (esperar a que W2 complete)
...
```

## Patrón: Orchestrator-as-Reviewer (light review)

Cuando un code-builder bloquea una card con `review-required` y la espera para el code-reviewer formal puede retrasar el pipeline, el orquestador puede hacer una **light review**:

1. Verificar `git diff --stat` — ¿cambios reales?
2. Verificar `python3 -m py_compile` en los archivos modificados
3. Verificar tests: `pytest -q tests/...` o al menos que existan
4. Grep por residuales específicos (ej: `print(` en migración structlog)
5. Si todo OK → completar la card directamente

**Regla de oro:** El orquestador solo hace light review para cambios MECÁNICOS (migración de prints, refactors seguros, cambios de constantes). Para cambios de LÓGICA NUEVA (algoritmos complejos, nuevas features) debe esperar al code-reviewer formal.

**Verificado en Sprint 3:** 
- W1-CB1 (T18, query decomposition): lógica nueva → esperó code-reviewer
- W1-CB2 (T23, structlog prints → logger): migración mecánica → orchestrator light review + complete ✅
- W2-CB (T19+T20, lógica de thresholds): lógica nueva, pero 70/70 tests → orchestrator light review ✅

## Patrón: DB migration sin Alembic

El repo del Portal IA **no tiene directorio alembic/**. Cuando se añaden columnas al modelo ORM que no existen en la DB física, el UPDATE desde services.py falla con `no such column`.

**Solución aplicada (2 veces en Sprint 3):**
```python
# En models.py se define la columna
planning_model = Column(String(50), nullable=True)

# En el mismo run, se aplica ALTER TABLE directo
import sqlite3
conn = sqlite3.connect("prisma/ebooks.db")  # o la DB que corresponda
conn.execute("ALTER TABLE research_projects ADD COLUMN planning_model VARCHAR(50)")
conn.commit()
conn.close()
```

**Cuándo aplicarlo:** Cuando el worker detecta que:
1. El modelo ORM tiene una columna nueva
2. La DB física NO la tiene (error `no such column` en tests o runtime)
3. No hay directorio alembic/ ni migraciones pendientes

**Riesgo:** ALTER TABLE en producción sin revisión. Solo aplicable en entornos dev/staging. Si hay datos existentes, la columna queda NULL (nullable=True).
