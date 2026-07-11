# Strategist Planning Card — Body Template

Para crear una card `strategist` que produzca un plan desde N master reports (input) → `plan_fases.md` (output único).

## Cuándo usar

- Auditoría completada con master reports, necesitas plan de remediación
- Proyecto grande nuevo, quieres que V4-Pro haga la descomposición multi-fase
- Migración/refactor que necesita plan estructurado antes de ejecutar
- Cualquier "convierte estos N documentos en un plan ejecutable"

## Template de body (pegar en `hermes kanban create --body "..."`)

```bash
Eres el ESTRATEGA del enjambre (DeepSeek V4-Pro, thinking=enabled). Tu trabajo es producir UN SOLO entregable: `plan_fases.md` con el plan completo del <NOMBRE_PROYECTO>.

## CONTEXTO DE <TIPO_PROYECTO>

<Breve resumen del estado actual + qué motivó la necesidad del plan.>

## ENTRADA: <N> MASTER REPORTS

Lee estos archivos en orden (cada uno contiene <qué tipo de info>):

1. `<path absoluto 1>` — <descripción 1-línea>
2. `<path absoluto 2>` — <descripción 1-línea>
...
N. `<path absoluto N>` — <descripción 1-línea>

## ENTREGABLE

Escribe UN SOLO archivo: `plan_fases.md` en `<path absoluto del output>`

Estructura EXACTA del archivo:

```markdown
# Plan de Fases: <nombre>

## Resumen ejecutivo
- Tamaño detectado: <heavy|medio|liviano>
- Número de fases: N
- Tiempo estimado total: Xh enjambre wall-clock + Yh mentor review
- Perfil principal: <name>

## Inventario de hallazgos (input)
<Resumen tabular del input>

## Fase 1: <nombre bloqueante>
### Por qué esta fase primero
<Justificación>

### Sprint Kanban equivalente: A9.1
- **T1 code-builder**: <título>
  - Archivos a tocar: <paths>
  - Acceptance criteria verificables
- **T2 test-writer**: <título>
  - Tests a escribir
- **T2.5 code-reviewer**: parents=[T1, T2]
- **T3 qa**: ejecuta T1+T2
- **T4 qa**: Master Report Fase 1

### Riesgo + rollback
<Qué puede salir mal, cómo revertir>

## Fase 2: ...
(repetir estructura)

## Gating criteria global
<Qué debe pasar para declarar A9 COMPLETO>

## Decisión sobre <SIGUIENTE FASE>
<Recomendación basada en los gaps que queden>

## Riesgos y dependencias cruzadas
<Conflictos entre fixes>
```

## REGLAS DURAS A RESPETAR

1. **NO ejecutes código**. Eres planning, NO building. Tu único output es `plan_fases.md`.
2. **NO propongas más de 6 fases**. Si pasa de 6, agrupa por dominio.
3. **Cero código mock**. Cada remediación debe tener un archivo de código REAL a tocar.
4. **Cero "fix later"**. Cada fase debe ser verificable end-to-end al cierre.
5. **Prioriza <CRITICAL sobre HIGH sobre MEDIUM sobre LOW>**. Si un HIGH bloquea funcionalidad de negocio, puede subir.
6. **Cada fase debe tener rollback plan concreto**.
7. **Estima tiempo REALISTA** (no 30 min para 6h de trabajo).
8. **Cita evidencia** de los input reports (no inventes paths).
9. **NO uses el snapshot `produccion/`** para paths de código. Server real: `<path real>`.

## CONTEXTO OPERATIVO DEL ENJAMBRE

- 12 profiles disponibles: strategist, researcher, code-builder, code-reviewer, test-writer, qa, qa-visual, maintainer, inbox-triage, km-agent, orchestrator, ops-watch
- Kanban DB: `~/.hermes/kanban.db`
- Cron LLM-pulse ID: `1eff8f596011`
- R-2 manual con verificación de disco OBLIGATORIO (R33+R34)
- Playwright NO funcional en qa-visual (R36) — usar curl-based smoke

## ENTREGABLE FINAL

Path: `<path absoluto del output>`

Cuando termines:
1. Escribe el archivo con `write_file`
2. Confirma con `ls -la <path>` y `wc -l <path>`
3. Reporta en el handoff: path + tamaño + número de fases + tiempo total estimado

NO crees más cards Kanban. NO invoques workers. SOLO escribe el plan y reporta.
```

## Procedimiento de invocación

```bash
# 1. R37: Sincronizar skills al profile strategist
for S in multi-phase-orchestrator agent-discipline kanban-orchestrator; do
  [ ! -d ~/.hermes/profiles/strategist/skills/devops/$S ] && \
    cp -r ~/.hermes/skills/devops/$S ~/.hermes/profiles/strategist/skills/devops/
done

# 2. R31-bis-smoke: opcional dummy card si el sprint es grande
# (no necesario para single planning card)

# 3. Crear la card con el template
cd /home/mentoria
hermes kanban create "PLAN-<NOMBRE>: <descripción corta>" \
  --assignee strategist \
  --skill "multi-phase-orchestrator" \
  --skill "agent-discipline" \
  --skill "kanban-orchestrator" \
  --body "$(cat <<'EOF'
<pegar el template de arriba, ajustando placeholders>
EOF
)" \
  --priority 0 \
  --max-runtime 900

# 4. Reanudar cron LLM-pulse para que el dispatcher levante
hermes cron resume 1eff8f596011

# 5. Esperar 5-15 min y verificar
~/.hermes/scripts/check_kanban_real.py
ls -la <output path>
```

## Tiempo esperado

- Strategist V4-Pro con thinking enabled: **5-15 min** para plan_fases.md denso
- Si el plan es muy denso (>3000 líneas), puede tardar 20-30 min
- Si el input es muy pequeño (<3 reports), 3-5 min
