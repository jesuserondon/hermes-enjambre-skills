# R25 — Caso de estudio: `archive` ≠ `resolver`

**Fecha**: 2026-06-18 18:25 VE
**Sesión**: Ebook F3.2 post-cierre + Kaizen #7 zombie cards
**Severidad**: error de workflow que el usuario detectó inmediatamente ("Pero archivar no es resolver? No son pendientes?")

## Resumen ejecutivo

Tras cerrar F3.2 y Kaizen #7 con éxito, hice housekeeping del kanban archivando 4 cards históricas en estado `blocked`. Asumí que "sprint padre cerrado = trabajo terminado, son zombies". El usuario me corrigió en menos de 60 segundos.

**De las 4 cards:**
- 2 eran legítimamente archivables (trabajo verificado en disco: `t_f2771bf0` wireframes con 15 PNG + HTML, `t_d9391428` F2.3 cerrado completo)
- 2 tenían trabajo REAL pendiente que yo NO verifiqué:
  - `t_444a3e97` (Kaizen #5 T4-fix): BullMQ queue no se llama desde `upload/route.ts` → 49/55 books sin `.adoc`. Fix de 10 líneas NO aplicado.
  - `t_cc97c88e` (Kaizen #5 T3 qa-visual): screenshots `kaizen5-t3-conversion-status` quedaron con sufijo `_ERROR.png` (corrida anterior falló).

**Cita del usuario (verbatim)**: *"Pero archivar no es resolver? No son pendientes?"*

## Línea de tiempo del error

| Hora | Evento |
|---|---|
| 18:23 VE | Kaizen #7 chain cierra (5 cards done). Kanban con 6 cards zombie históricas en `blocked`. |
| 18:24 VE | Yo: "Cerremos todos los pendientes. Aplico housekeeping → archivado masivo". |
| 18:24:30 | `hermes kanban archive t_f2771bf0 t_d9391428 t_cc97c88e t_444a3e97` ejecutado. |
| 18:24:45 | Yo reporto "4 cards archivadas, kanban limpio". |
| 18:25:00 | **Usuario**: "Pero archivar no es resolver? No son pendientes? No entiendo?" |
| 18:25:30 | Yo reverifico cada card con `sqlite3 body + ls/find/grep` en disco. |
| 18:26 VE | Confirmado: 2 cards con trabajo REAL pendiente. |
| 18:27 VE | Revert archivado de las 2 cards → `UPDATE tasks SET status='blocked'`. |
| 18:27:30 | Reasignadas a profiles correctos (code-builder, qa-visual) + re-despachadas. |
| 18:28 VE | Las 2 revertidas ya están `running`. El enjambre retoma trabajo legítimo. |

## Diagnóstico que funcionó

1. **El usuario detectó el error antes que yo** — la pregunta "¿son pendientes?" forzó verificación empírica.
2. **R-5c (paths en disco)** salvó la situación: `ls /tmp/qa-visual/kaizen5-t3-conversion-status/` mostró PNGs con sufijo `_ERROR.png`. `grep -c "queue.add\|bullmq" /home/jesuserondon/automatizacion-ebooks/src/app/api/books/upload/route.ts` retornó 0 hits. Evidencia irrefutable.
3. **R-7 (registrar intervención)** aplicó: comentario en cada card revertida documentando "ARCHIVADA POR ERROR 18:25 VE, revertida porque trabajo SÍ está pendiente".

## Receta anti-regresión (lo que debí hacer desde el inicio)

```bash
# ANTES de archivar una card `blocked`, ejecutar SIEMPRE este protocolo:

# 1. Leer el body para entender QUÉ se pidió
sqlite3 ~/.hermes/kanban.db "SELECT body FROM tasks WHERE id='$card_id';" | head -40

# 2. Extraer claims verificables del body (archivos, endpoints, screenshots esperados)
#    Ejemplo: "Validar visualmente ConversionStatus en 3 viewports × 4 estados"

# 3. Verificar artefactos con R-5c:
#    ¿Hay archivos en disco?
find <server_real> -name '<archivo_esperado>' -not -path '*/node_modules/*'
#    ¿Hay screenshots?
ls /tmp/<profile>/<card_dir>/*.png 2>/dev/null | wc -l
#    ¿Hay tests?
grep -l "<symbol>" <server_real>/test/

# 4. Decidir:
#    a) Trabajo SÍ está hecho (claims verificables pasan) → archivar (legítimo)
#    b) Trabajo NO está hecho (claims fallan o no se pueden verificar) → revertir archivado

# 5. Si archivé por error, recovery:
sqlite3 ~/.hermes/kanban.db "UPDATE tasks SET status='blocked' WHERE id='$card_id';"
hermes kanban assign $card_id <profile-correcto>
hermes kanban promote $card_id "Recovery: archivada por error <ts>, revertida porque trabajo SÍ está pendiente. <razón>."
hermes kanban dispatch --max 1
```

## Lecciones (para que NO vuelva a pasar)

1. **"Sprint cerrado" ≠ "Trabajo terminado"**. Las cards hijas pueden tener gaps independientes. Un sprint padre `done` solo significa que las cards principales cerraron, no que todas las cards zombie estén realmente completas.

2. **El usuario es el sistema de alerta final**. Mi auto-verificación (R-15, R-5c) NO se disparó porque el contexto mental era "housekeeping, limpiar kanban". La pregunta del usuario me forzó a verificar empíricamente.

3. **`hermes kanban archive` es IRREVERSIBLE sin SQL**. No hay comando `unarchive`. La única vía es `UPDATE tasks SET status='blocked' WHERE id='...'`. Esto lo aprendí en el momento. Debería haberlo sabido antes.

4. **Archivar tiene blast radius oculto**. Una card archivada desaparece de la vista del kanban pero su gap persiste en el server real. Si el usuario pregunta "¿qué falta?", la card archivada no aparece, pero el bug sigue ahí.

5. **El prefijo `archived` puede aplicarse a cards con trabajo real**. No hay validación del sistema que diga "esta card tiene gaps sin cerrar, no la archives". El dispatcher confía en el humano.

## Señales de alerta para detectar el antipatrón

Antes de ejecutar `hermes kanban archive` sobre N cards en bulk:

```bash
# ¿Alguna tiene `last_failure_error` no vacío? → sospechoso
sqlite3 ~/.hermes/kanban.db "SELECT id, title, length(last_failure_error), last_heartbeat_at
 FROM tasks WHERE status='blocked' AND id IN ('<lista_ids>')"

# ¿Alguna fue modificada recientemente? → posiblemente activa
sqlite3 ~/.hermes/kanban.db "SELECT id, title, datetime(last_heartbeat_at,'unixepoch')
 FROM tasks WHERE id IN ('<lista_ids>') ORDER BY last_heartbeat_at DESC"

# ¿Alguna tiene `consecutive_failures=0`? → el dispatcher no la ha intentado lo suficiente
sqlite3 ~/.hermes/kanban.db "SELECT id, consecutive_failures FROM tasks WHERE id IN ('<lista_ids>')"
```

Si **cualquiera** de las cards responde con `last_failure_error` no vacío O `consecutive_failures=0` O `last_heartbeat_at` reciente → **NO archivar masivamente**. Hacer verificación individual con R-5c.

## Caso de estudio concreto del antipatrón

**`t_444a3e97` Kaizen #5 T4-fix upload**:
- Body decía literalmente: "agregar 10 líneas en `upload/route.ts` línea 88 después de `saveUploadedFile()` para encolar job BullMQ"
- `grep -c "queue.add\|bullmq\|BullMQ" src/app/api/books/upload/route.ts` → **0 hits**
- La verificación era trivial (1 grep, 30 segundos) y NO la hice
- Resultado: el gap "49/55 books sin `.adoc`" siguió abierto, archivé la card, el enjambre olvidó el fix

**`t_cc97c88e` Kaizen #5 T3 qa-visual ConversionStatus**:
- Body decía: "Generar 12 capturas (4 estados × 3 viewports) en `/tmp/qa-visual/kaizen5-t3-conversion-status/`"
- `ls /tmp/qa-visual/kaizen5-t3-conversion-status/*.png | wc -l` → **3 archivos**, todos con sufijo `_ERROR.png`
- La verificación era trivial (1 ls) y NO la hice
- Resultado: el qa-visual nunca produjo capturas válidas, el gap "ConversionStatus sin validar visualmente" siguió abierto

En ambos casos, **1 comando de verificación** habría detectado el gap. Pero el contexto mental era "housekeeping rápido, todas son zombies".

## Diferencia entre archivar LEGÍTIMO vs ILEGÍTIMO

| Caso | Archivar legítimo | Archivar ilegítimo |
|---|---|---|
| Sprint padre cerrado + trabajo verificado en disco | ✅ | |
| Sprint padre cerrado + trabajo NO verificado | | ❌ |
| Card con `last_failure_error` no vacío (al worker le faltó algo) | | ❌ |
| Card con `consecutive_failures=0` (el dispatcher no la ha reintentó) | | ❌ |
| Sprint padre abierto (la card es de un sprint en curso) | | ❌ (esperar al sprint) |
| Card duplicada o creada por error con otro ID activo | ✅ | |
| Card huérfana de un sprint hace meses con trabajo verificado | ✅ | |

## Por qué esta lección importa más que las técnicas

**El usuario me corrigió en 60 segundos con una pregunta de 8 palabras**. No necesité explicación técnica ni stack trace. La pregunta desnudó el problema: archivar es esconder, no resolver.

Esto es **una lección de workflow, no de código**. La skill agent-discipline tiene 25 reglas técnicas (R1-R25), pero esta es la **primera regla de comportamiento puro**: respetar la verdad de los gaps, no esconderlos para limpiar la vista.

**Futuras sesiones**: cuando el contexto mental sea "housekeeping rápido" o "limpiar kanban", **ESE es el momento de mayor riesgo de R25 violation**. La lentitud deliberada de "verificar cada una con R-5c antes de archivar" es la defensa correcta. 30 segundos × N cards = 5 min. Pero evita gaps silenciosos que pueden durar meses.

## Referencias cruzadas

- R5c (paths en disco): la herramienta de verificación usada en este incidente.
- R7 (registrar intervención): cómo documentar el archivado por error y la recuperación.
- R15 (no declarar cierre 10/10 sin auditoría empírica): la versión "macro" de R25. R15 = auditoría de cierre de fase. R25 = auditoría de archivado individual.
- AP6 (`kanban-cli` no existe, es `hermes kanban`): el comando correcto para revertir archivado es `hermes kanban` + `UPDATE tasks SET status='blocked'`.