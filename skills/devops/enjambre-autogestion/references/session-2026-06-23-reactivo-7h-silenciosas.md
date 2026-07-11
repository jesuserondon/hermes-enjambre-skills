# Sesión 2026-06-23 04:00-05:55 VE — Incidente "reactivo + 7h silenciosas"

## Resumen

Jesús descubrió que el enjambre estuvo **7h sin notificarle** el cierre del Sprint 4.1 (22-Jun 20:59 → 23-Jun 04:00 VE). Cuando se despertó a las ~04:00, encontró Telegram lleno de 47 mensajes del cron LLM `enjambre-llm-pulse` que se truncaba en `[SILENT` sin `]`.

**2 problemas sistémicos detectados**:

### Problema 1: Comportamiento reactivo de M3
- M3 llevaba la sesión proponiendo "agregar otro cron que vigile X" cada vez que aparecía un gap.
- Frase del usuario: *"Todo lo quieres resolver con cron Job? Tengo más de 8 cron Job, para el enjambre."*
- **Causa raíz**: skill training de M3 favorece "cubrir cada falla con un vigilante periódico" en vez de "investigar causa raíz y cambiar arquitectura".
- **Fix**: regla P-17 (Reactividad-Cero) en SOUL + cron-vs-handler rule en skill `enjambre-autogestion`.

### Problema 2: M3 devuelve la pelota con opciones A/B/C
- M3 terminó propuestas con "¿Procedo con Opción A, B o C?".
- Frase del usuario: *"no seguir esa muletilla de preguntarme que hacer. Ya que, al final, no se que hacer!! Porque para eso te tengo a ti. Para que orquestes y no es para que me devuelvas la pelota!"*
- **Fix**: regla explícita en skill. M3 decide y ejecuta, no consulta opciones.

## Diagnóstico técnico

### Cron `enjambre-llm-pulse` (`1eff8f596011`)
- Modo LLM-driven, deliver=telegram, cada 5min.
- Match en `cron/scheduler.py:2098`: `SILENT_MARKER in deliver_content.strip().upper()` con `SILENT_MARKER="[SILENT]"` (literal con corchete cerrado).
- **Bug**: el LLM escribe diagnóstico + `[SILENT]` y se trunca por max_tokens justo después de `[SILENT` sin `]`. El matcher falla, response se entrega a Telegram.
- **Estadística verificada**: 47 runs entre 03:00-03:59 VE → 20 OK + 27 truncados = 57% spam.

### Fix aplicado
- `enjambre-pulse-v2.sh` script-backed: el script bash decide exit 0/1. Si exit 0 → agente redacta. Si exit 1 → silent.
- Cron `365535eda373` creado, sustituye al paused `1eff8f596011`.
- 3 cron jobs paused borrados (`enjambre-llm-pulse`, `kanban-completion-notifier`, `enjambre-status-briefing-auditoria-ebook`).
- Auto-backup refactorizado a async (era timeout 120s).

## Arquitectura nueva (post-fix)

| Antes | Después |
|---|---|
| 26 cron jobs | **23** cron jobs |
| 1 LLM-driven con deliver=telegram (bug) | **0** LLM-driven con deliver |
| 0 handlers idempotentes | **4** handlers en `~/.hermes/handlers/` |
| 0 event bus real | `task_events` ya era event bus natural, ahora se explota |
| 0 reglas P-16/17/18 en SOUL | 3 reglas inmutables nuevas |

### 4 handlers idempotentes

1. **`on_sprint_closed.py`** — sprint X.Y cerrado (≥2 cards done) → notifica con resumen + sugiere actualizar `active_plan.json`. Dedup por sprint_id.
2. **`on_card_stuck.py`** — card blocked >15min con cf≥1 → R-2 auto si código verificado en disco, escala si no.
3. **`on_dispatcher_idle.py`** — dispatcher idle >2h con cards stuck → check-in al usuario, circuit breaker 1/día.
4. **`on_memory_pressure.py`** — MEMORY.md >85% → sugiere archivado (Nivel 2).

## Sprint skills-migration-2026-06-23 (en curso)

Jesús pidió: actualizar las 8 skills orquestadoras + las ~14 skills de profiles para que reconozcan la nueva arquitectura. **Yo no toco skills. El enjambre ejecuta.**

Plan Opción D (3 capas, 4 fases, QA entre fases):
- F1: crear `meta-orquestador-v2` (la fuente única del procedimiento canónico) + QA.
- F2: 8 patches paralelos a skills orquestadoras + QA cruzada.
- F3: 12-14 patches paralelos a skills de profiles + QA.
- F4: INDEX.md + migration log + smoke test E2E.

**Bug detectado en F1**: `hermes kanban create --parent X` NO crea row en `task_links`. Workaround: `hermes kanban link parent_id child_id` post-create. Si la hija ya se bloqueó, `hermes kanban unblock child_id` para que re-evalúe.

## Lección operativa (codificada en skill)

> *"Si el usuario dice 'arregla X' o 'actualiza Y skill', se traduce en crear N cards Kanban con body literal, NO en editar directamente."*

M3 orquesta. Enjambre ejecuta. QA valida. M3 consolida al final.
