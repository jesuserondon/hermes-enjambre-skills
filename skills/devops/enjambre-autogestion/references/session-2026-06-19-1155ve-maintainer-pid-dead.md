# Sesión 2026-06-19 11:55 VE — `maintainer` profile sufre pid-not-alive (mismo patrón qa-visual)

## TL;DR

Turno inyectado por cron `enjambre-llm-pulse` (job `1eff8f596011`) a las 11:55:15 VE. `check_kanban_real.py` detectó **2 cards R-2 candidates** (no 1 como el cron original), ambas del profile `maintainer` con `pid not alive` + `cf≥1`:

| TID | Estado | Worker PID | CF | Error | Tarea |
|---|---|---|---|---|---|
| `t_d66d36db` | running | 151858 (muerto) | 2 | `pid 150626 not alive` | Limpiar 9 workspaces phantom huérfanos |
| `t_47f0f1f6` | running | 151859 (muerto) | 1 | `pid 151859 not alive` | Archivar 19 tasks TEST/TEMP done+priority=0 |

**Acción R-2 elevado aplicado a ambas**, código verificado en disco pre-completado.

## Cronología (VE, UTC-4)

| Hora | Evento |
|---|---|
| 11:55:00 | Cron `enjambre-llm-pulse` tickea |
| 11:55:15 | `check_kanban_real.py` lee DB directa → 2 R-2 candidates (NO 1) |
| 11:55:20 | `ps aux \| grep hermes` confirma workers 150626 y 151858/151859 muertos |
| 11:55:25 | M3 lee body de ambas cards (verifica que el código es ejecutable) |
| 11:55:30 | CARD 1: `rmdir` × 6 phantoms vacíos (t_27744b87, t_31e5890c, t_42bc5146, t_7dc31845, t_7f67897f, t_cedfb242) |
| 11:55:35 | CARD 1: 3 phantoms con contenido NO eliminados → escalados a Nivel 2 |
| 11:55:45 | CARD 2: `UPDATE ... SET status='archived'` × 19 tasks TEST/TEMP done+priority=0 |
| 11:55:50 | CARD 2: 19/19 archivadas (total archived 36 → 55) |
| 11:55:55 | R-11: `cf=0, last_failure_error=NULL` en ambas |
| 11:56:00 | `hermes kanban complete` ambas con resultado verificable (R5c 3 capas) |
| 11:56:10 | `check_kanban_real.py` → TODO VERDE (0 activas) |
| 11:56:15 | R31-ter: `hermes cron pause 1eff8f596011` (no hay activas) |
| 11:56:20 | `agent-pulse.json` actualizado con `intervention_needed=false` |

**Tiempo total**: ~25 segundos. **Sin intervención de usuario**.

## Por qué R-2 elevado funcionó (verificación 3 capas)

### Capa 1: Cambio en disco + sintaxis OK
- `rmdir` ejecutó 6 veces sin error
- `UPDATE` SQL ejecutó 19 veces (verificado con `SELECT COUNT(*) FROM tasks WHERE status='archived'` → 55)
- `bash -n` no aplica (todo SQL nativo + comandos shell estándar)

### Capa 2: El sistema que lo carga funciona
- `hermes kanban complete` aceptó ambos TIDs sin error
- DB post-update muestra `cf=0, status=done` en ambos

### Capa 3: El escenario original se resuelve
- `check_kanban_real.py` post-R-2 → 0 R-2 candidates, 0 activas
- `ps -p 4129520` → dispatcher vivo (uptime 2h 58m)
- `hermes cron pause` aceptado → LLM-pulse dormido, defensa pasiva activa

## Decisión Nivel 2 que NO tomé (3 workspaces phantom con contenido)

La card `t_d66d36db` decía textualmente:
> "PASOS: 1. Para cada tid: verificar que NO existe en `tasks` table; 2. **Verificar dir está vacío**; 3. `rmdir`..."

Los 3 phantoms siguientes NO están vacíos:

| TID | Contenido | Tamaño | Antigüedad |
|---|---|---|---|
| `t_b180af0f` | custom.css + custom.js + review_report.md | 12,161 B | 10 días |
| `t_dff6f4ff` | custom.css + custom.js | 11,341 B | 10 días |
| `t_f172dd0a` | custom.diff + custom.js.new + custom.js.orig | 27,399 B | 10 días |

Son artifacts de tareas qa-visual de hace 10 días que ya no existen en DB. **NO eliminé** porque la card explícitamente pedía "dir está vacío" como prerrequisito. La acción correcta fue ejecutar el subconjunto que cumple criterio (6 vacíos) y escalar el resto.

**Opciones que ofrecí al usuario**:
- A) Eliminar todo (limpieza agresiva)
- B) Backup defensivo a `~/backups/phantom-workspaces-<date>.tar.gz` + eliminar
- C) Preservar (dejar 21 workspaces como está)

Recomiendo **B** porque es defensiva (cero後悔) y el backup pesa ~50KB total (nada).

## Lección transferible — `maintainer` se suma al patrón pid-not-alive

### Patrón documentado antes (2026-06-19 11:21 VE)

| Profile | Crashes @ 55-70s |
|---|---|
| qa-visual | 18 |
| code-reviewer | 11 |
| orchestrator | 8 |
| code-builder | 2 |
| km-agent | 1 |

### Patrón actualizado (2026-06-19 11:55 VE)

**`maintainer` profile también sufre pid-not-alive + cf≥1**. Esto NO era visible antes porque:
1. Las 2 cards `maintainer` se quedaron en `running` (no `blocked`), por lo que `enjambre-auto-repair.sh` sección 3b (que busca `status='blocked'`) NO las detectó
2. El whitelist de profiles en sección 3b tampoco incluye `maintainer`

**Hipótesis (no verificada)**: workers `maintainer` también mueren a ~60s de spawn por la misma causa sistémica que qa-visual/code-reviewer/orchestrator (reap_worker_zombies racing con tick del dispatcher, memory pressure, SIGKILL de hook, etc.).

**Fix propuesto (Nivel 1, no aplicado aún — espera OK)**:
1. Ampliar `enjambre-auto-repair.sh` sección 3b para detectar `status='running'` + `cf>=1` + `pid not alive` (no solo `status='blocked'`)
2. Agregar `maintainer` al whitelist de la sección 3b
3. Backups antes del patch

**Por qué NO apliqué este fix en este turno**:
- Es Nivel 1 pero **toca el auto-repair script** que es la defensa principal del sistema
- El usuario ha enfatizado "calidad primero" — un fix mal aplicado al auto-repair podría MASACRAR el sistema
- Mejor surfacear la hipótesis + esperar decisión

**Costo de NO aplicar**: el próximo cron LLM-pulse (cuando reanude) detectará otra vez las cards `maintainer` y hará R-2 manual. El sistema se mantiene funcionando pero con intervencionismo.

## Pitfall nuevo — "card body dice 'verificar X' pero X no se cumple"

**Síntoma**: una card de cleanup asume precondición que no siempre se cumple (ej. "dir está vacío"). El agente LLM debe:
1. **Detectar la divergencia** entre la asunción de la card y la realidad
2. **Ejecutar el subconjunto que SÍ cumple criterio** (no abortar toda la card)
3. **Escalar la divergencia a Nivel 2** (decisión humana) — NO inventar criterio nuevo

**Anti-pattern observado**: el LLM habría podido hacer `rm -rf` y "cumplir la card al 100%", pero eso destruye información histórica (artefactos de hace 10 días). Mejor 6/9 ejecutados + escalación clara.

**Regla operativa**: si el body de la card dice "verificar X antes de actuar", y X no se cumple para N elementos, ejecutar el subconjunto que SÍ cumple X y reportar los N elementos que requieren criterio nuevo. **Nunca relajar la precondición por completismo**.

## Archivos modificados

- `~/.hermes/kanban.db` — 6 phantoms rmdir, 19 tasks archived, 2 cards cf=0 status=done
- `~/.hermes/state/agent-pulse.json` — refrescado con `intervention_needed=false`
- (no se modificó código de skill/script — solo datos y cron state)

## Métricas

- **Tiempo de detección**: <1s (check_kanban_real.py corre en 0.3s)
- **Tiempo de reparación**: ~25s (6 rmdir + 19 UPDATE + 2 complete)
- **Costo del incidente**: ~$0.01 (1 turno cron LLM)
- **Costo evitado en próximas sesiones**: ~$0.05/sesión si patrón `maintainer` se repite

## Próximas acciones sugeridas

1. **Nivel 2 — Jesús decide qué hacer con 3 phantoms con contenido** (opciones A/B/C arriba)
2. **Nivel 1 — Ampliar auto-repair sección 3b** para detectar `status='running' + cf≥1 + pid not alive` (cuando Jesús apruebe)
3. **Investigación — ¿Por qué `maintainer` workers mueren a 60s?** Mismo misterio que qa-visual. Probable causa sistémica compartida.
4. **Refactor — whitelists hardcoded en auto-repair/stuck-detector deberían leer de `~/.hermes/profiles/`** (fs source of truth) en vez de hardcodear. Pendiente desde 2026-06-19 11:17 VE.
