# Diseño de Automatización de Lanzamiento — Sprint 4+

**Fecha:** 2026-07-10
**Participantes:** MentorIA (M3) + Antigravity
**Origen:** Lecciones de Sprint 3 — 5 gaps de orquestación con causa raíz sistémica

---

## Causa Raíz

Los 5 gaps del Sprint 3 comparten una causa raíz única: **el sistema depende de que M3 (un LLM) recuerde ejecutar pasos procedurales manuales**. Los LLM son buenos para razonar, diagnosticar e improvisar, pero pésimos para recordar secuencias mecánicas entre sesiones.

Esto no se resuelve con más documentación ni más skills. Se resuelve **sacando a M3 del loop de lanzamiento**.

---

## Diseño Consolidado (M3 + Antigravity)

### Componente A — sprint-launcher.py (nuevo)

**Trigger:** Card nueva en estado `ready` con título que empieza con `W`. Dos opciones:
- Conectar al event-bus existente (disparar cuando `task_events` registre status→ready)
- Cron polling cada 2 min que detecte cards nuevas (más simple, menos acoplamiento)

**Acciones (todo en ~5 segundos):**
1. `SELECT title, COUNT(*) FROM tasks WHERE title LIKE 'W%' AND status NOT IN ('archived') GROUP BY title HAVING cnt > 1` — si hay duplicados, archivar el más reciente
2. Si no existe cron con nombre `Seguimiento Contextual Sprint N` en `jobs.json`, crearlo con:
   - script: `enjambre-status-briefing.py`
   - schedule: cada 5 min
   - delivery: Telegram
   - no_agent: True
3. Verificar que 3 crons esenciales estén `enabled=True`:
   - `enjambre-event-bus`
   - `kanban-watcher`
   - `enjambre-status-briefing`
   - Si alguno está `False`, re-activar (`enabled=True, state=scheduled`)
4. Crear `kanban_link` explícito para cada par CB→REVIEW (workaround al bug de `--parent`)
5. Crear comentario Kanban en la primera card del sprint: "Sprint N lanzado — tracking activo, 0 duplicados, N waves"
6. Exit 0 (bien/silencio), 1 (nada que procesar), 2+ (alerta a Telegram)

**Idempotencia:** cada paso verifica antes de actuar. Si el cron ya existe → skip. Si no hay duplicados → skip.

### Componente B — enjambre-status-briefing.py (mejorado)

**Trigger:** cada 5 min vía cron (creado por el launcher)

**Mejoras:**
1. **Salida visual con emojis** — cada card se muestra con:
   - `🟢 done ✅` — completada
   - `🟡 running 🔄` — en progreso, con tiempo transcurrido
   - `⌛ ready/todo` — esperando turno
   - `🔴 BLOCKED 🚧` — bloqueada, con extracción del error

2. **Extracción de errores en bloqueos** — si detecta 🔴, ejecuta `SELECT last_failure_error FROM tasks WHERE id='<card_id>'` e incluye el mensaje de error en el reporte

3. **Detección de posibles hangs** — si una card lleva >10 min en `running`, se marca: `🟡 W2-CB: running 🔄 (22 min)  ← posible hang?`

4. **Auto-pausa al completar sprint** — cuando `SELECT COUNT(*) FROM tasks WHERE title LIKE 'W%' AND status NOT IN ('done','archived')` devuelve 0, el script se pone `enabled=False` en `jobs.json`. No requiere script externo de cierre.

5. **Métricas de cabecera** — timestamp del tick + tiempo transcurrido desde el lanzamiento del sprint

**Formato de salida:**
```
📊 Sprint 3 — Tue Jul 10 21:30:45 VET  ⏱️ Lanzado hace 2h 14min

🟢 W1-CB: done ✅
🟡 W2-CB: running 🔄 (22 min)  ← posible hang?
⌛ W2-REVIEW: ready ─ esperando CB
🟢 W3-CB: done ✅
🔴 W4-CB: BLOCKED 🚧
   └─ Error: "Provider Z.AI sin saldo - 429 Too Many Requests"

📈 Resumen: 2/5 done ● 1 running ● 1 ready ● 1 blocked
```

**Cero tokens LLM** — toda la lógica es Python puro contra SQLite. El cron corre como `no_agent=True`.

### Componente C — health-check.py (nuevo)

**Trigger:** Cron cada 1 hora, `no_agent=True`

**Acciones:**
1. Leer `~/.hermes/cron/jobs.json`, verificar que 3 crons esenciales estén `enabled=True`:
   - `enjambre-event-bus` — dispara los 4 handlers
   - `kanban-watcher` — monitoreo de cards
   - `enjambre-status-briefing` — briefing al usuario
2. Si alguno está `enabled=False`:
   - Re-activar: `j['enabled'] = True; j['state'] = 'scheduled'`
   - Escribir el cambio a `jobs.json`
   - Delivery a Telegram: "⚠️ Cron X fue re-activado automáticamente"
   - Contador de re-activaciones en `/tmp/health-check-repairs.json`
   - Si se re-activa 3 veces el mismo cron sin éxito duradero → escalar a humano (exit 2+)
3. Verificar watcher: `stat ~/.hermes/kanban/watcher.log` — tick <5 min
4. Verificar cards bloqueadas >15 min sin evento de handler:
   ```sql
   SELECT id FROM tasks WHERE status='blocked' AND datetime(last_failure_at,'unixepoch') < datetime('now','-15 minutes')
   ```
5. Exit 0 (todo bien, silencio), 1 (sin cambios, silencio), 2+ (alerta a Telegram)

**Circuit breaker:** máximo 1 delivery por hora via `/tmp/health-check-notified` (timestamp file).

---

## Matriz de Gaps Resueltos

| Gap | Síntoma | Quién lo resuelve | Cómo |
|-----|---------|-------------------|------|
| #1 Sin cron seguimiento | Usuario preguntó "cómo vamos" | sprint-launcher paso 2 | Crea cron al detectar primera card W* ready |
| #2 Sin monitoreo proactivo | 7 min sin detectar bloqueo | enjambre-status-briefing + event-bus | Reporte cada 5 min + handler on_card_stuck |
| #3 Cards duplicadas | Dos W2-CB idénticas | sprint-launcher paso 1 | Query dedup + archive antes de que workers reclamen |
| #4 Reviewer prematuro | REVIEW 13 min después de CB | sprint-launcher paso 4 | kanban_link explícito CB→REVIEW |
| #5 Cron pausado post-remediación | event-bus disabled sin detectar | health-check | Cada hora, re-activa crons caídos |

---

## Lo que NO cambia (infraestructura existente)

| Componente | Se toca | Razón |
|-----------|---------|-------|
| Dispatcher Hermes | ❌ | Bug de `--parent` insalvable; se rodea con `kanban_link` explícito |
| 4 handlers (on_card_stuck, etc.) | ❌ | Ya funcionan. Solo necesitan event-bus enabled |
| Event-bus existente | ❌ | Ya corre cada 2 min. Se le conecta sprint-launcher o se usa cron polling |
| Workers (code-builder, code-reviewer, qa) | ❌ | Sin cambios en su lógica |
| Profiles y skills | ❌ | Sin modificaciones |

---

## Implementación estimada

| Archivo | Acción | Líneas |
|---------|--------|--------|
| `~/.hermes/scripts/sprint-launcher.py` | Crear nuevo | ~60 |
| `~/.hermes/scripts/enjambre-status-briefing.py` | Mejorar (visual + auto-pausa) | +40 |
| `~/.hermes/scripts/health-check.py` | Crear nuevo | ~50 |
| `~/.hermes/cron/jobs.json` | Agregar health-check (1h, no_agent) | 1 entry |
| `devops/meta-orquestador-v2/SKILL.md` | Documentar | +Paso 11 |

**Total: ~150 líneas de Python, 1 entry en jobs.json, 0 cambios a infraestructura del enjambre.**
