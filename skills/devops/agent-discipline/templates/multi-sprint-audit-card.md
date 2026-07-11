---
name: multi-sprint-audit-card
description: Card body template for multi-sprint technical audit (5-card pattern: T1 map + T2 fixtures + T2.5 cross-review + T3 execute + T4 verdict). Origin: ebook audit A1-A8 (2026-06-20/21). Use when user asks for "auditoría profunda", "audit sprint multi-card", or "revisar X con verificación end-to-end".
---

# Card body template — Multi-sprint technical audit sprint

> **Origen**: validado en sprints A1-A8 de la auditoría profunda del proyecto Ebook (`/home/mentoria/workspace/Proyecto Ebook/PLAN_AUDITORIA_PROFUNDA_2026-06-20.md`). 8 sprints ejecutados en ~5.5 horas wall-clock con 1 GAP grave (A3 cerrado sin verificar — R33), 3 gaps sistémicos (código fantasma HOTFIX — R34, 2FA rate limit explota workers — R35, Playwright workers mueren — R36), y 0 falsos positivos. 12+ R-2 manuales aplicados con verificación de disco.

## Cuándo usar este template

Cualquier sprint de auditoría técnica que cumpla:
- **5 tareas canónicas** (T1 mapear + T2 diseñar/fixtures + T2.5 code-review cruzado + T3 ejecutar + T4 reportar)
- **Patrón R31 estricto** (T1+T2 paralelas → T2.5 → T3 → T4 con parents explícitos)
- **Entregable verificable en disco** (un report maestro + N artifacts auxiliares)
- **Verdict binario** (GO / NO-GO / CONDITIONAL) al cierre

NO usar para:
- Sprints de feature development (esos usan multi-fase-orchestrator, no este patrón)
- HOTFIX de un bug específico (esos son 1-2 cards, no 5)
- Tareas de limpieza/mantenimiento (esos usan maintainer directamente, sin audit chain)

## Estructura del sprint (5 cards)

### Card T1 — Code-review / mapeo (code-reviewer o researcher)

```bash
~/.hermes/bin/kanban-create-safe \
  --assignee code-reviewer \
  --skills "agent-discipline,kanban-worker" \
  --priority 3 \
  --title "<SPRINT>-T1: <descripción específica>" \
  --body "DEPENDENCY: ninguna (paralela a T2). SPRINT: <SPRINT> — <nombre>.

TAREA: <acción concreta con verbos medibles>.

<LISTA DE ARCHIVOS A REVISAR / ENDPOINTS A MAPEAR / FIXTURES A CREAR>

PREGUNTAS A RESPONDER:
1. <pregunta 1>
2. <pregunta 2>
... (5-8 preguntas máximo)

ENTREGABLE: ~/.hermes/audits/<proyecto>/<SPRINT>/<SPRINT>-T1-<artefacto>.md con:
- Tabla de archivos revisados (path + LOC + propósito)
- Análisis de cada pregunta (respuesta + evidencia: línea exacta)
- Lista priorizada de riesgos (CRITICAL/HIGH/MEDIUM/LOW)
- Recomendaciones para T2 (qué fixtures/datos crear)
- Recomendaciones para T3 (qué casos ejecutar)

HANDOFF: Al cerrar, escribir comment con: total archivos, total LOC, total riesgos, distribución por severidad."
```

**Patrón clave**: el body NO debe decir "investigar X" (genérico). Debe decir "leer `path/al/archivo.ts` y responder las 8 preguntas específicas, con línea exacta del código como evidencia". Si el body es ambiguo, el worker va a inventar el scope.

**Variantes por perfil** (lección A1-A8):
- **researcher** (A1, A6-T1): para tareas de catalogación/mapeo puro sin código que cambiar. Más rápido en leer archivos.
- **code-reviewer** (A2-T1, A3-T1, A4-T1, A5-T1, A7-T1): para code-review con quality-gate. Más lento pero más riguroso.
- **strategist** (A8-T2.5): para validación de prioridades/ejecutabilidad. NO usar para code-review normal.

### Card T2 — Diseño / fixtures / datos de prueba (test-writer)

```bash
~/.hermes/bin/kanban-create-safe \
  --assignee <profile> \
  --skills "agent-discipline,kanban-worker" \
  --priority 3 \
  --title "<SPRINT>-T2: <descripción>" \
  --body "DEPENDENCY: ninguna (paralela a T1). SPRINT: <SPRINT>.

TAREA: <crear N fixtures / diseñar M test cases / preparar datos>.

<LISTA DE FIXTURES O CASOS REQUERIDOS>

VERIFICACIONES POST-CREACIÓN:
- <cómo verificar cada fixture>
- <métricas esperadas>

<cleanup script o rollback plan>

ENTREGABLE: ~/.hermes/audits/<proyecto>/<SPRINT>/<SPRINT>-T2-<artefacto>.md con:
- Lista de fixtures (path + size + descripción)
- Output de <herramienta de verificación>
- Hashes/checksums para reproducibilidad
- Comando de cleanup

NO usar en producción todavía (eso es T3).
NO modificar <path que es sagrado>.

HANDOFF: Al cerrar, escribir comment con: total fixtures, total bytes, hashes, comando de cleanup."
```

**Patrón clave**: cleanup script SIEMPRE presente. Si T3 falla, hay rollback explícito.

**R35 — Si los fixtures requieren login en :3005, ESPECIFICAR credenciales en el body** (lección A3-T3 + A4-T3):
```
CREDENCIALES:
- audit-a4@tmsve.com / Audit2026Test! (sin 2FA, role=editor)
- Verificado con curl real: HTTP 200, require2fa:false
- Para tests que requieran 2FA, usar master jrondon@tmsve.com + TOTP
- Rate limit A2:21 (5 logins/60s): máximo 5 logins por minuto
```

### Card T2.5 — Code-review cruzado (code-reviewer, con parents)

```bash
hermes kanban create "<SPRINT>-T2.5: Code-review cruzado T1+T2" \
  --assignee code-reviewer \
  --skill agent-discipline \
  --skill kanban-worker \
  --priority 3 \
  --body "DEPENDENCY: parents=[t_T1, t_T2]. NO EJECUTAR hasta T1 Y T2 done.

TAREA: Code-review cruzado de T1 + T2 para validar metodología y detectar gaps.

ENTREGABLE: ~/.hermes/audits/<proyecto>/<SPRINT>/<SPRINT>-T2.5-review.md con:

1. Validación de metodología T1:
   - ¿Se cubrieron <N> archivos listados en la card?
   - ¿Las <M> preguntas tienen respuesta con evidencia?
   - ¿Riesgos priorizados con criterio?

2. Validación de metodología T2:
   - ¿Las <N> fixtures existen en <path>?
   - ¿<verificación> confirma <propiedad>?
   - ¿Cleanup script existe y es ejecutable?

3. Cross-check riesgos T1 vs fixtures T2:
   - ¿Las fixtures cubren los riesgos identificados en T1?
   - Gaps detectados: G1, G2... (si los hay)

4. Tests NO-destructivos adicionales recomendados:
   - Sugerir 2-3 test cases extra que T3 debería ejecutar
   - Cada uno con: nombre, precondición, comando exacto, expected result

5. Riesgos del plan de carga (no DoS):
   - ¿Los fixtures son seguros para subir a <servidor> sin degradar servicio?
   - ¿Algún fixture podría colgar el worker si no hay timeout?

CRITERIOS DE APROBACIÓN (todos para GO):
- T1 cubrió N/N archivos, respuestas con evidencia
- T2 creó N/N fixtures, verificación correcta
- Gaps entre T1 y T2 son 0 o explicados
- No hay riesgo de DoS detectable
- 2+ test cases extra sugeridos para T3

HANDOFF: Al cerrar, escribir comment con verdict (GO/NO-GO) y lista de tests que T3 debe ejecutar." \
  --parent t_T1 \
  --parent t_T2
```

**Patrón clave**: el T2.5 es el que decide si T3 se lanza o se reabre. Es el "quality gate" del sprint.

### Card T3 — Ejecución (test-writer, con parents)

```bash
hermes kanban create "<SPRINT>-T3: Ejecutar <acción>" \
  --assignee test-writer \
  --skill agent-discipline \
  --skill kanban-worker \
  --priority 3 \
  --body "DEPENDENCY: parents=[t_T1, t_T2, t_T2.5]. NO EJECUTAR hasta T2.5 done y GO.

TAREA: Ejecutar <acción concreta> contra <endpoint/DB/servidor>.

PRECAUCIONES (R28):
- BACKUP PREVIO: cp <archivo crítico> <ruta de backup>
- USUARIO DE PRUEBA: usar <usuario de prueba existente>. Si no existe, crearlo con scope limitado.
- Si un test causa 500 en <servidor>, ABORTAR y reportar
- TIMEOUT: <N>s por <unidad> (justificar el número)

PROCEDIMIENTO POR <UNIDAD>:
1. <paso 1: comando exacto>
2. <paso 2: polling/verificación>
3. <paso 3: validación>

EJECUTAR <N> FIXTURES + CASOS EXTRA DE T2.5:
- <fixture 1>
- <fixture 2>
...

ENTREGABLE: ~/.hermes/audits/<proyecto>/<SPRINT>/<SPRINT>-T3-evidence.md con:
- Tabla: <unidad> × (<métricas>)
- Output de <herramientas de verificación> ANTES y DESPUÉS
- Output de <logs del sistema> filtrado
- Backup path
- Lista de hallazgos con severidad

HANDOFF: Al cerrar, escribir comment con: total ejecutados, total PASS, total FAIL, distribución de hallazgos por severidad." \
  --parent t_T1 \
  --parent t_T2 \
  --parent t_T2.5
```

**Patrón clave**: backup + usuario de prueba + timeout + abort-on-500 SIEMPRE. Si el test es destructivo, el cuerpo de la card debe decir exactamente qué se destruye y cómo se restaura.

**R35 aplicado al T3** (lección A3-T3 + A4-T3): el body DEBE especificar credenciales audit-ready. Si no, los workers explotan en retry-loop con 401/timeout.

**R36 aplicado al T3** (lección A5-T3): NO asignar Playwright a qa-visual. Si T3 requiere screenshots, usar curl-based fallback o reasignar a test-writer con preflight `pip install playwright`.

### Card T4 — Reporte maestro + verdict (qa, con parents)

```bash
hermes kanban create "<SPRINT>-T4: <Reporte maestro> + verdict GO/NO-GO" \
  --assignee qa \
  --skill agent-discipline \
  --skill kanban-worker \
  --priority 3 \
  --body "DEPENDENCY: parents=[t_T1, t_T2, t_T2.5, t_T3]. NO EJECUTAR hasta T3 done.

TAREA: Redactar <reporte maestro> final con verdict GO/NO-GO y lista priorizada de fixes.

ENTREGABLE: ~/.hermes/audits/<proyecto>/<SPRINT>/MASTER-<SPRINT>-<TIPO>-<FECHA>.md con:

## 1. Executive Summary
- Verdict final: GO | NO-GO | CONDITIONAL
- <tabla de métricas clave>
- ¿Listo para <siguiente fase> o requiere remediación?

## 2. Tabla de Hallazgos/Resultados
Para cada hallazgo/resultado:
| ID | Sev/Estado | Endpoint/Path | Comportamiento | Estado | Comando Repro |

## 3. Análisis por Categoría
<Si aplica OWASP, áreas, etc.>

## 4. Evidencia
- Link/path a T1, T2, T2.5, T3 artifacts
- Link/path a todos los logs de evidence/

## 5. Recomendaciones Priorizadas
CRITICAL primero:
- Cada fix: descripción + esfuerzo (S/M/L) + assignee + dependencias

## 6. Verdict
- GO: 'Proceder a <siguiente>'.
- NO-GO: '<N> hallazgos CRITICAL sin fix. NO proceder hasta remediarlos.'
- CONDITIONAL: 'Proceder PERO con plan de remediación en paralelo.'

HANDOFF: Al cerrar, escribir comment final con verdict y conteo de hallazgos. Esta es la última card; el watcher notificará al cerrar." \
  --parent t_T1 \
  --parent t_T2 \
  --parent t_T2.5 \
  --parent t_T3
```

**Patrón clave**: el verdict es siempre binario (GO/NO-GO/CONDITIONAL). El "CONDITIONAL" es para cuando hay hallazgos CRITICAL pero la cadena puede seguir con remediación en paralelo (es lo que pasó en A2 con los 3 HOTFIX).

**R33 aplicado al T4** (lección A3-T4): antes de declarar "AUDITORÍA COMPLETA", el qa DEBE re-ejecutar los 3-5 hallazgos CRITICAL/HIGH más críticos para confirmar que no son cierres fantasma. Esto es la "R5b master 2FA verification" — smoke test con curl/git log real.

## Convenciones del template

### Namespacing de archivos

```
~/.hermes/audits/<proyecto>/<SPRINT>/
  ├── <SPRINT>-T1-<artefacto>.md
  ├── <SPRINT>-T2-<artefacto>.md
  ├── <SPRINT>-T2.5-review.md
  ├── <SPRINT>-T3-evidence.md
  ├── MASTER-<SPRINT>-<TIPO>-<FECHA>.md
  ├── evidence/          ← logs individuales de T3
  └── ...                ← archivos auxiliares (fixtures, scripts, etc.)
```

### Convención de handoff JSON

Los workers DEBEN cerrar con un comment JSON estructurado (no prosa libre):

```json
{
  "deliverable": "/path/al/archivo",
  "total_<métrica>": N,
  "verifications": {
    "<check_1>": true/false,
    "<check_2>": true/false
  },
  "decisions": [
    "<decisión 1: por qué se hizo así>",
    "<decisión 2: trade-off considerado>"
  ]
}
```

Esto permite al agente M3 verificar la entrega en segundos (parsear JSON, validar paths) sin leer prosa.

**R34 — verificación de R-2 manual**: si la card toca código, el comentario DEBE incluir `git_log_line` con el SHA del commit. Si el SHA no aparece en `git log` real, NO promover.

### Convención de severidad

```
CRITICAL = vuln activa / pérdida de datos / caída de servicio
HIGH     = bypass de auth / data exposure / RCE potencial
MEDIUM   = defense-in-depth faltante / hardening recomendado
LOW      = cosmético / style / mejora DX
```

NO inflar CRITICAL. Si todo es CRITICAL, nada es. Limitar a 4-6 CRITICAL por sprint.

## Tiempo estimado por sprint

| Fase | Minutos | Driver |
|---|---|---|
| T1 code-review | 15-25 | Velocidad de lectura del code-reviewer |
| T2 fixtures | 15-30 | Si los fixtures son realistas (5MB .docx) o triviales (5KB JSON) |
| T2.5 review cruzado | 10-15 | Si T1 y T2 son consistentes |
| T3 ejecución | 30-60 | Si hay que hacer polling + DB verification + log analysis |
| T4 reporte | 10-15 | Plantilla + tabular resultados |
| **Total** | **80-145** | **Wall-clock con paralelización: 60-90min** |

**Datos reales A1-A8** (5.5h wall-clock total, 8 sprints):
- A1 sync: 9min
- A2 security (5 cards + 3 HOTFIX): 60min
- A3 pipeline: 50min (incluye RETRY por gap R33)
- A4 pipeline F2.2/2.3: 50min
- A5 UI/UX: 30min (con Playwright gap R36, fallback curl)
- A6 performance: 50min
- A7 adversarial: 30min
- A8 master report: 15min

## Lecciones aprendidas en A1-A8 (2026-06-20/21)

### Sprint A1-A4 (2026-06-20 22:00 → 2026-06-21 02:30 VE)

1. **`hermes kanban list --status all` NO existe** → siempre usar `--status <uno>` específico o filtrar en post-procesado. El flag `--status all` da error silencioso.
2. **`kanban-create-safe` NO soporta `--parent`** → para cards con DAG, preflight manual + `hermes kanban create` directo. Documentado en R29a.
3. **`review-required` con handoff limpio requiere R-2 manual del agente M3** → ver `references/r-2-gap-review-required-2026-06-20.md`. La frecuencia fue 1 por sprint (4 en 4 sprints), asumible manualmente, pero documentar fix de raíz.
4. **Verificar entrega con 2 fuentes mínimo** (DB + filesystem), no fiarse de un solo query.
5. **El agente LLM puede reportar "TODO VERDE" sin haber verificado** → R10-calle elevado: si el agente tiene las herramientas, DEBE usarlas antes de declarar OK al usuario.

### Sprint A5-A8 (2026-06-21 02:30 → 03:25 VE) — lecciones críticas

6. **R33 — Verificación de 3 capas OBLIGATORIA antes de promover R-2**: A3-T4 cerró "GO" sin verificar disco, sistema que carga, escenario original. Resultado: 1 sprint cerrado mal, 2 horas perdido en RETRY posterior. **Regla**: R-2 NO es "confiar en el handoff", es "verificar el handoff en disco (path existe, >5KB, head coincide), en git/Db (commit existe, filas correctas), y re-ejecutar el escenario original".

7. **R34 — Código fantasma en HOTFIX**: A2:21 (rate limit) + A2:24+25 (security headers) reportaron `done` con `changed_files` y SHA256, pero `git log` no mostraba los commits. El código se "escribió" al working tree pero `git commit` falló silenciosamente. **Receta para R-2 sobre código**:
   ```bash
   cd <repo> && git log --oneline -3   # ¿el commit del worker está?
   git diff HEAD -- <ruta en handoff>  # ¿hay cambios sin commitear?
   # Si ambos vacíos → código fantasma, NO promover
   ```
   **Aplicar bien funcionó** en A2-REOPEN (commit `2543ebf`, `bbe7eb3` reales). La diferencia fue pedir preflight estricto y body con "con verificación de disco".

8. **R35 — Audit user sin 2FA para tests contra :3005**: A3-T3 + A4-T3 explotaron en retry-loop con `auditoria-2fa@tms.local` (2FA + rate limit 5/60s + TOTP 30s expiry). TOTP expiraba antes de poder reusarse. **Receta**: crear `audit-<sprint>@tmsve.com` con `role=editor`, `is2faEnabled=0`, password conocido. **Ahorra 1+ hora de retry-loop por sprint**. Requiere Nivel 1 (INSERT en DB) pero vale la pena aprobarlo de una vez al inicio.

9. **R36 — Playwright no funcional en qa-visual workers**: 3+ qa-visual workers murieron a ~80s en A5 (Playwright NO instalado en venv de Hermes, browser binary SÍ en `~/.cache/ms-playwright/`). **Workaround**: curl-based smoke + documentar el gap. **Fix de raíz** (Nivel 1): `pip install playwright && playwright install chromium`. **Regla**: si 3+ workers consecutivos del mismo profile mueren a 80s sin output → pausar asignaciones y abrir gap.

10. **Patrón "qa-visual workers mueren consistentemente a 80s"**: NO seguir reasignando a qa-visual. Mejor reasignar a test-writer o curl-based fallback. El gap de tooling es real.

11. **R5b — Master 2FA verification antes de cerrar auditoría**: en A8-T4, antes de declarar "AUDITORÍA COMPLETA", ejecutar smoke que re-valida los 3-4 HOTFIX más críticos (TOTP replay, rate limit, security headers, MIME gate). Si el smoke pasa → A8 cierra. Si falla → RETRY. Documentado en `references/r5b-master-2fa-verification.md`.

12. **Wall-clock real de A5-A8**: 50min wall-clock (vs 60-90min estimados). El enjambre se aceleró porque A5-A7 no requirieron código nuevo (solo lectura + tests). A8 fue orchestration puro (15min).

13. **Patrón "auto-repair section 3b funciona para cron LLM"**: durante A5-A8, el cron LLM aplicó R-2 automático 2 veces (A3-T3-REOPEN + A2:21-REOPEN) sin intervención del usuario. Esto valida que el watchdog de auto-repair está operativo. Pero NO detectar `status='running' + pid-dead + cf=0` (el gap que abrió R36).

14. **El usuario NO quiere R-2 sin evidencia REAL**: durante la sesión completa, Jesús pidió "Sin preguntar, A5 → A8 secuencial". Pero cuando reporté "A3 GO" sin verificar, respondió "?". La R-2 automática es bienvenida SOLO cuando el agente verificó las 3 capas antes. La R-2 "basada en confianza del handoff" rompe la confianza del usuario.

## Relación con otras skills

- `multi-phase-orchestrator` — para proyectos >500 palabras, este template es UN sprint de los N planificados
- `kanban-orchestrator` — para detalles del dispatcher y la mecánica de promoción
- `agent-discipline` R1-R36 — para los pitfalls R29a, R-2 elevado, R10-calle elevado, R33-R36
- `user-communication-rules` — para el formato de burbuja final al cerrar cada sprint (✅ qué hice / 📊 qué encontré / 🎯 qué decidir)

Ver también:
- `references/r-2-gap-review-required-2026-06-20.md` — gap específico del patrón R31
- `references/r33-r36-2026-06-21-auditoria-ebook-sesion.md` — **NUEVO 2026-06-21** lecciones detalladas de la sesión auditoría A1-A8
- `references/r5b-master-2fa-verification.md` — protocolo de verificación final
- `/home/mentoria/workspace/Proyecto Ebook/PLAN_AUDITORIA_PROFUNDA_2026-06-20.md` — plan completo que originó este template
