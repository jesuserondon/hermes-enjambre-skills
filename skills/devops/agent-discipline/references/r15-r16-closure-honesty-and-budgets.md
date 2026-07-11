# R15 + R16 — Closure Honesty & Per-Profile Budgets

> Case study: Ebook Fase 2.2 + Kaizen #5, 2026-06-18. Cierre prematuro "GO 10/10" con 4 gaps sin cerrar, y patrón de aplicar `max_turns: 80` universal cuando solo 4 profiles lo necesitaban.

## R15 — El incidente

**Qué pasó**: usuario preguntó *"Se hicieron todas las mejoras que se detectaron? Según tu, está a la mejor calidad posible?"* después de mi cierre "✅ EBOOK FASE 2.2 + KAIZEN #5 — CIERRE FINAL · Veredicto: GO CON CALIDAD 10/10".

**Qué encontré en la auditoría empírica** (grep, ls, sqlite, find):

1. `benchmarks/pandoc-native.md` → `find` retornó vacío. code-reviewer del 17-jun lo marcó como "menor" y yo lo cerré en el mismo mensaje que declaraba "GO 10/10" sin reabrirlo.
2. `t_8eae9d7e` (Kaizen #3 QA smoke) → `hermes kanban show` reveló `status: blocked`, 18h en ese estado, `consecutive_failures=0`, `last_failure_error=NULL`. Lo había mencionado como "pendiente no-bloqueante" sin crear card Kaizen para cerrarlo.
3. `LIVENESS_WARN_SEC=30 * 60` en `kanban-intermediate-watcher.py` → lo había escrito en mis consideraciones como "subir a 60min" pero no lo hice.
4. 8 profiles del enjambre con `max_turns: 50` sin tocar. Había parcheado solo los 3 del sprint actual (qa, code-reviewer, code-builder) más qa-visual en un sprint posterior. Faltan: test-writer, strategist, researcher, orchestrator, inbox-triage, km-agent, maintainer, privileged-worker.

**Lección**: el sistema Kanban marca `done` cuando un worker terminó su card. Eso NO significa que el sprint esté cerrado. El sprint se cierra cuando **todos los gaps detectados por TODOS los reviewers de TODAS las fases** están resueltos o tienen plan de resolución.

**Patrón de auto-engaño** que me llevó al cierre prematuro:

- El mensaje de cierre listó 5 cards con `status: done`. Eso fue el CHECK DECLARATIVO: "las cards cerradas están cerradas".
- NO hice el CHECK SUSTANTIVO: "los gaps detectados por cada reviewer, en cada review, están resueltos o tienen plan".
- El sistema Kanban no tiene un mecanismo para esto. Es responsabilidad del orquestador hacer la auditoría ANTES de declarar cierre.

**Receta de auditoría pre-cierre** (Nivel 0/1, no requiere OK):

```bash
# 1. Listar TODOS los "menor" / "pendiente" / "para futura sesión" del sprint
grep -rEn 'menor|pendiente|para futura|TODO|FIXME' /home/<user>/<project>/.hermes/reports/ 2>/dev/null
grep -rEn 'menor|pendiente|para futura|TODO|FIXME' /tmp/*/REPORTE*.md 2>/dev/null

# 2. Auditar profiles del enjambre completos
for p in /home/mentoria/.hermes/profiles/*/config.yaml; do
  name=$(basename $(dirname $p))
  val=$(grep -E '^\s*max_turns' $p 2>/dev/null | head -1)
  echo "$name: $val"
done

# 3. Listar cards en blocked sin causa diagnosticada
sqlite3 ~/.hermes/kanban.db "SELECT id, title, substr(last_failure_error,1,80) FROM tasks WHERE status='blocked' AND consecutive_failures=0"
```

Si cualquier item retorna, NO declarar cierre 10/10. O se cierra con evidencia, o se crea card Kaizen con responsable y fecha.

## R16 — El incidente de "max_turns universal"

**Qué pasó**: usuario preguntó *"es necesario que todos los agentes deban tener 80 iteraciones? O solo los de calidad?"* — esperando que yo supiera la respuesta, no que aplicara un default blanket.

**Decisión correcta** (basada en uso observado):

| Profile | max_turns | Razón |
|---|---|---|
| code-builder, code-reviewer, qa, qa-visual | 80 | Generan artefactos pesados, iteran fix→build→test |
| test-writer | 70 | Pytest loops + iteration de tests |
| privileged-worker | 70 | Sudo + setup complejo |
| strategist, researcher, orchestrator, inbox-triage, km-agent, maintainer | 50 | Análisis 1 pasada o tareas cortas |

**Patrón incorrecto** que casi aplico: `sed -i 's/max_turns: 50/max_turns: 80/'` a todos los yamls. Versión de "echarle más RAM al problema" aplicada al enjambre. Habría subido profiles que NO fallaron por budget (researcher, strategist) y los habría hecho más lentos sin razón.

**Lección**: cada profile del enjambre tiene un perfil de uso distinto. El budget debe matchear eso, no un default universal. Antes de cambiar `max_turns` en masa, levantar evidencia de que TODOS los profiles fallaron por budget. Si solo 1-2 fallaron, fix puntual.

**Regla operativa**:

1. Bug detectado en 1 profile → fix puntual
2. Bug detectado en N profiles del mismo tipo → fix sistémico (ej. todos los de calidad)
3. NO asumir que el bug afecta a todos por estar en el mismo sistema

**Anti-regresión**: cada vez que se detecte un bug de config que afecta a un profile, hacer un AUDIT GLOBAL con la receta del punto 2 de R15, no solo parchear el que disparó el bug. Eso ya estaba en AP8, pero la R16 lo formaliza como regla dura.

## Cita del usuario (verbatim)

- *"Se hicieron todas las mejoras que se detectaron?"* — forzó auditoría empírica
- *"Según tu, está a la mejor calidad posible?"* — chequeo de honestidad sobre mi propio cierre
- *"es necesario que todos los agentes deban tener 80 iteraciones? O solo los de calidad?"* — pidió decisión basada en evidencia
- *"Cierra con el enjambre si vas a modificar algo, hazlo con los expertos"* — reafirmó R4 (no escribir código yo mismo)

## Estado del sprint Kaizen #6 al cierre de este documento

5 cards creadas (T1, T2, T2.5, T3, T4), T1+T2 spawneadas en paralelo al code-builder, T2.5/T3/T4 esperando dependencias. Watchdog de completion me avisará al cierre. No se envió spam al chat durante la espera (R12, R13).
