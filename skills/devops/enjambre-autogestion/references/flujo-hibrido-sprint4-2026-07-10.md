# Flujo Híbrido Sprint 4+ — Referencia operativa

**Origen:** 2026-07-10 — Lecciones Sprint 3 + diseño consensuado M3/Antigravity
**Archivo maestro de discusión:** `~/workspace/Estudio MOA/portal-content-audit-2026-07-08/lecciones_orquestacion_sprint3.md` (sección 18)
**Diseño arquitectónico completo:** `meta-orquestador-v2/references/diseno-automatizacion-lanzamiento-2026-07-10.md`

## Principio rector

**LLM planifica en Markdown → Script determinista ejecuta → LLM verifica**

NUNCA delegar operaciones de sistema (SQL a kanban.db, editar jobs.json) a un LLM — aunque sea otro perfil. El script es el que escribe en la base de datos.

## Pipeline de lanzamiento

```bash
# 1. Strategist escribe el plan (solo Markdown, 0 SQL)
#    Formato: YAML frontmatter o viñetas con patrón:
#    - TXX — Título — assignee [depende de TYY]

# 2. Strategist invoca el launcher
python3 ~/.hermes/scripts/sprint-launcher.py --plan 02_plan_sprint_N.md

# 3. Verificar
sqlite3 ~/.hermes/kanban.db "SELECT id, title, status FROM tasks WHERE title LIKE 'W%'"
python3 -c "import json; d=json.load(open('/home/mentoria/.hermes/cron/jobs.json')); print([j['name'] for j in d['jobs'] if 'Sprint' in j.get('name','')])"
```

## Componentes

| Script | Path | Trigger |
|--------|------|---------|
| sprint-launcher.py | ~/.hermes/scripts/sprint-launcher.py | Invocado por strategist post-plan |
| enjambre-status-briefing.py (mejorado) | ~/.hermes/scripts/enjambre-status-briefing.py | Cron cada 5 min, no_agent=True |
| health-check.py | ~/.hermes/scripts/health-check.py | Cron cada 1h, no_agent=True |
