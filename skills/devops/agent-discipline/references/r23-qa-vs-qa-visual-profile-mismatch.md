# R23 — Caso de estudio: `qa` (funcional) vs `qa-visual` (screenshots)

**Fecha**: 2026-06-18
**Sesión**: Ebook Sprint F3.2 (Editor + Preview + Metadata)
**Severidad**: bloqueó F3.2 durante ~10 min, requirió intervención manual + nueva card

## Resumen ejecutivo

El orchestrator profile, al crear las cards de Sprint F3.2, asignó T4 con `assignee=qa` cuando el plan canónico decía "T4 qa-visual". El `qa` profile no tiene Playwright ni skill `playwright-ui-qa`, por lo que corrió 80/80 iteraciones sin converger (sin escribir `task_runs.summary` ni artefactos). El antipatrón se manifiesta como "iteration budget exhausted" pero NO es un problema de budget — es asignación incorrecta.

## Línea de tiempo

| Hora (VE) | Evento |
|---|---|
| 17:30:19 | `qa` profile spawneado para `t_9a2485d9` (run 386) |
| 17:30:25 — 17:38:42 | 80 iteraciones usadas, sin `summary` escrito |
| 17:38:42 | Run 386 → `timed_out` |
| 17:38:42 | Dispatcher detecta `consecutive_failures=1`, relanza automáticamente |
| 17:38:43 | Run 387 spawneado |
| 17:39:35 — 17:44:25 | Segundo run, otras 80 iteraciones |
| 17:44:25 | Run 387 → `gave_up` |
| 17:44:25 | `consecutive_failures=2`, dispatcher **NO relanza más** (circuit breaker) |
| 17:44 | Card queda `blocked` permanentemente hasta intervención manual |
| 21:30:19 | (Más tarde) Verifico estado, detecto antipatrón, escalo budget 80→150 |
| 21:30:25 | (Más tarde) Re-despachar qa (run 388 ya estaba activo, pero también creó `t_bfd48eb3` con `qa-visual` para cobertura real) |

## Diagnóstico que funcionó

**Lo que NO funcionó** (mi primer instinto): subir budget 80→150 y re-despachar. La card volvió a gastar 80 iteraciones y se bloqueó de nuevo.

**Lo que SÍ funcionó** (después de verificar):
1. `sqlite3 kanban.db "SELECT summary, outcome, error FROM task_runs WHERE task_id='t_9a2485d9'"` → `summary=''`, `outcome IN ('timed_out','gave_up')`. **El LLM no convergió**, no escribió nada.
2. `sqlite3 kanban.db "SELECT title, assignee FROM tasks WHERE id='t_9a2485d9'"` → título dice "QA Visual — Sprint F3.2", assignee=`qa`. **MISMATCH**.
3. `ls /home/mentoria/.hermes/profiles/qa/skills/devops/` → solo tiene `kanban-worker` (sin playwright-ui-qa). **Confirmado: wrong profile**.
4. `cat /home/mentoria/.hermes/profiles/qa-visual/skills/devops/` → tiene `kanban-worker` + `playwright-ui-qa`. **El profile correcto**.

## Receta aplicada

```bash
# 1. Verificar archivos del profile equivocado
cat /home/mentoria/.hermes/profiles/qa/config.yaml | grep -A3 toolset
# Resultado: toolsets: kanban, hermes-cli (sin browser/playwright)

# 2. Confirmar que el profile correcto tiene lo necesario
ls /home/mentoria/.hermes/profiles/qa-visual/skills/devops/
# Resultado: kanban-worker, playwright-ui-qa

# 3. Crear card nueva con assignee correcto
hermes kanban create \
  --assignee qa-visual \
  --priority 5 \
  --workspace dir:/home/jesuserondon/automatizacion-ebooks \
  --max-runtime 1800 \
  --body "$(cat /tmp/qa_visual_f32_body.md)" \
  "F3.2 QA-Visual: 12+ screenshots editor page (split-pane + 4 previews + metadata + Ctrl+S) en 3 viewports"
# → t_bfd48eb3 (qa-visual)

# 4. NO cerrar la card vieja, dejar en blocked como evidencia del antipatrón
# (no la eliminé, no la archivé — queda como lección histórica)

# 5. Comentar la card vieja explicando por qué se creó la nueva
hermes kanban comment t_9a2485d9 "Antipatrón R23: assignee=qa (no qa-visual). qa no tiene Playwright. Card t_bfd48eb3 creada con assignee=qa-visual para cobertura real."
```

## Lecciones para futuras sesiones

1. **Antes de subir budget, verificar el assignee**. ¿El profile tiene las skills necesarias para la tarea? 30 segundos de `ls <profile>/skills/devops/` ahorran 10 minutos de gave_up + nueva card.

2. **El orchestrator puede equivocarse en el assignee**. R20 dice "NO planificar la descomposición yo mismo", pero NO significa "confiar ciegamente en lo que el orchestrator crea". Verificar el `assignee` de cada card que el orchestrator spawnea antes de dejarla correr.

3. **`task_runs.summary` vacío es señal inequívoca de LLM no convergió**. Si después de un `gave_up`/`timed_out` el `summary` está vacío, NO es recoverable. El LLM iteró sin escribir nada útil. Recovery con `unblock+complete` es apropiado SOLO si hay artefactos verificables (en worktree, en /tmp/<profile>/, en `task_events.commented`).

4. **`consecutive_failures >= 2` es el threshold del circuit breaker**. Verificado contra el dispatcher. A partir de ahí, la card NO se relanza sola. Necesita intervención manual (`unblock` o reset SQL).

5. **El budget por profile se puede cambiar mid-flight**. Cambié `qa/config.yaml` y `qa-visual/config.yaml` mientras había tasks `running` y el dispatcher respetó el nuevo budget en el siguiente run. NO requiere restart del gateway.

## La pregunta que NO me hice: ¿subir budget incentiva loops?

**Pregunta del usuario (2026-06-18 21:43 VE)**: "He visto un patrón de aumento de las interacciones de qa. Teníamos 15, luego pasamos a 30. Después a 80. Y ahora 150. Será que, al ver que tiene tanto, a cada vez hace las interacciones para que se co suma todas? O son inferencias mías?"

**Respuesta con datos del log** (`/home/mentoria/.hermes/profiles/qa/logs/agent.log`):

```
2026-06-11 05:24 Turn ended: max_iterations_reached(25/25)  ← budget 25
2026-06-11 05:28 Turn ended: max_iterations_reached(25/25)  ← budget 25
2026-06-11 19:27 Turn ended: max_iterations_reached(50/50)  ← budget 50
2026-06-12 20:43 Turn ended: max_iterations_reached(50/50)  ← budget 50
2026-06-15 21:00 Turn ended: max_iterations_reached(50/50)  ← budget 50
2026-06-18 17:38 qa run 386: timed_out (80/80)            ← budget 80
2026-06-18 17:44 qa run 387: gave_up  (80/80)             ← budget 80
```

**Conclusión**: el budget es un **techo duro**, NO un objetivo. El agente corre hasta convergir O hasta el techo. **Subir budget NO incentiva loops** — los loops ya existían; el techo solo decide cuánto duran.

**El patrón histórico** (15→30→80→150) sugiere una de dos cosas:
- (A) Las tareas legítimas cada vez demandan más turnos porque el proyecto crece.
- (B) Las tareas NO legítimas (mismatch profile↔tarea) usan TODO el techo porque no pueden convergir.

En este sprint (R23) es claramente **(B)**: el `qa` no tenía tools para hacer QA visual, iteró 80 veces sin convergir, habría hecho lo mismo con 150/300/1000.

**Receta correcta** (que debí aplicar desde el inicio):
1. **Verificar aptitud del profile** ANTES de tocar budget. ¿El `assignee` tiene las skills para esta tarea?
2. Si NO es apto → fix de asignación (crear card nueva con profile correcto), NO budget.
3. Si SÍ es apto y aún falla → entonces SÍ es budget, subir con moderación.

**Regla de oro**: budget por profile se elige por **complejidad esperada de la tarea**, no por "le doy más por si acaso". 80 cubre el 95% de tareas reales; 150 es para outliers justificados (E2E tests con muchos steps, multi-page QA). Subir más de 200 sin justificación = señal de que el problema es otro.

## Señales de alerta temprana (early warning)

Para evitar este antipatrón en futuras sesiones:

```bash
# Antes de despachar una card, validar el assignee:
sqlite3 ~/.hermes/kanban.db \
  "SELECT t.id, t.title, t.assignee, group_concat(s.skill_name) as skills
   FROM tasks t
   LEFT JOIN task_skills s ON s.task_id = t.id
   WHERE t.status='ready'
   GROUP BY t.id"
# Verifica que el título del task matchee con las skills del assignee.

# Si title LIKE '%Visual%' Y assignee='qa' (no qa-visual):
#   → R23 violation. Crear nueva card con assignee correcto.
```

## Referencias cruzadas

- R11 (cambio de config + unblock mismo turno): threshold `consecutive_failures >= 2` documentado.
- R20 (NO planificar descomposición yo mismo): el orchestrator PUEDE equivocarse en el assignee, verificar siempre.
- R22 (flujo HOTFIX): aplica cuando T2.5 detecta críticos REALES. NO aplica para antipatrón de asignación de profile.
- AP4 (`gave_up` ≠ budget): este incidente es el segundo ejemplo real de "no es budget, es otra cosa".