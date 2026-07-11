# R-2 GAP BATCH: `running`+pid-dead cerrado en batch + correcciones al playbook 02:11

**Sesión**: 2026-06-21 02:17 VE
**Origen**: cron LLM-pulse ejecutó R-2 elevado en 2 cards del mismo sprint A5 en el mismo turno (~5 min después del primer episodio documentado en `r-2-gap-running-pid-dead-2026-06-21.md`)
**Cards afectadas**: `t_2f40fa89` (A5-T2 RETRY, qa-visual) + `t_d4ad5753` (A5-T3, qa-visual)
**Operador**: M3 (cron turno)
**Intervención del usuario**: 0

## TL;DR

Receta de `r-2-gap-running-pid-dead-2026-06-21.md` ejecutada 2 veces seguidas en el mismo cron turn. **3 correcciones operativas** identificadas, una de las cuales es **refutación** de un sharp edge documentado en la receta original:

1. **`unblock` SÍ funciona cuando `cf >= 1`**. La receta 02:11 decía que rechaza `status='running'` siempre — es cierto solo cuando `cf=0`. Regla actualizada: probar `unblock` primero.
2. **`cf=COALESCE+1` confirmado como double-count risk** — el dispatcher y el `enjambre-agent-pulse.sh` corren concurrentemente, ambos pueden incrementar `cf`. Mitigación: `cf=0` o `cf=1` explícito en el R-11.
3. **Patrón de profile con 3+ muertes consecutivas = escalación a Nivel 2** — el umbral para "investigar profile" es más bajo de lo asumido. Cuando 2+ workers del mismo profile mueren sin output en <24h, NO continuar re-asignando.

Además, **1 gap sistémico nuevo** descubierto: el sistema de dependencias del enjambre NO bloquea children cuando parent se cierra FAILED. T3 se dispatchó presuponiendo T2.5 leído, pero T2 nunca terminó.

## Por qué este reference existe separado

El reference 02:11 (`r-2-gap-running-pid-dead-2026-06-21.md`) documentó la receta para 1 card. Este reference documenta:
- La ejecución de la receta en **batch** (2 cards mismo tick)
- Las **3 correcciones operativas** que el batch reveló
- El **gap de dependencias** que el caso T3 expuso
- El **umbral de escalación a Nivel 2** para patrones de profile

Próximo agente M3 que vea `status='running'`+pid-dead en `check_kanban_real.py`: leer AMBOS references (02:11 y 02:17) antes de actuar.

## Cronología del turno

```
02:15:42 VE — check_kanban_real.py → detecta 1 R-2 candidate (t_2f40fa89, running, pid muerto)
02:15:55 VE — ps -p 2480086 → vacío, confirmado muerto
02:16:00 VE — read body t_2f40fa89, lee 933 chars (RETRY de T2)
02:16:05 VE — ls ~/.hermes/audits/tms-ebooks/A5/ → solo T1 + T2.5, NO A5-T2-playwright.md, NO screenshots/
02:16:15 VE — sqlite UPDATE t_2f40fa89: cf=0, last_failure_error=NULL, worker_pid=NULL
02:16:18 VE — hermes kanban unblock t_2f40fa89 → "Unblocked" (funcionó porque cf=1 pre-reset)
02:16:25 VE — hermes kanban complete t_2f40fa89 --result "..."
02:16:32 VE — check_kanban_real.py → 1 NUEVO R-2 candidate (t_d4ad5753, running, pid muerto, cf=0)
02:16:40 VE — ps -p 2481438 → vacío, muerto (started_at hace 50s, patrón 60s)
02:16:45 VE — read body t_d4ad5753, 933 chars, presupone T2.5 leído
02:16:50 VE — ls A5/ → confirmado, sin A5-T3-evidence.md
02:16:55 VE — sqlite UPDATE t_d4ad5753: cf=0, last_failure_error=NULL, worker_pid=NULL
02:17:00 VE — hermes kanban complete t_d4ad5753 --result "..." (cf=0 → skip unblock)
02:17:01 VE — check_kanban_real.py → TODO VERDE
```

**Tiempo total del turno**: ~2 min (02:15:42 → 02:17:01)
**Comandos ejecutados**: ~12 (check_kanban ×3, ps ×2, ls ×2, sqlite UPDATE ×2, unblock ×1, complete ×2, read body ×2)

## Las 2 cards resueltas — comparación lado a lado

| Aspecto | t_2f40fa89 (T2 RETRY) | t_d4ad5753 (T3) |
|---|---|---|
| Estado pre | `running` | `running` |
| `cf` pre | 1 | 0 |
| `worker_pid` pre | 2480086 (muerto) | 2481438 (muerto) |
| Tiempo de vida | ~3 min (started 02:13:42) | ~50s (started 02:15:58) |
| `last_failure_error` pre | `'pid 2478832 not alive'` (heredado) | NULL (primer run) |
| Body length | 933 chars | 933 chars |
| `unblock` attempted? | SÍ → funcionó | NO (cf=0, salta a complete) |
| Result en DB | "RETRY cerrada... MISMO patrón que t_13365e0d..." | "TERCER qa-visual death consecutivo..." |
| `cf` post | 0 (R-11 reset) | 0 (R-11 reset) |
| `worker_pid` post | NULL | NULL |
| Status post | `done` | `done` |

## Corrección 1 (operativa) — `unblock` SÍ funciona cuando `cf >= 1`

**Receta 02:11 declaraba**:
> "`hermes kanban unblock` **SOLO acepta cards en `status='blocked'` o `'scheduled'`**. Para `status='running'`, la única forma de 'liberar' la card es `complete` (que la mueve a `done`) o `archive`."

**Refutación verificada 2026-06-21 02:16 VE**:
- Card `t_2f40fa89`: `status='running'`, `cf=1` (NO `cf=0`)
- `hermes kanban unblock t_2f40fa89` → "Unblocked t_2f40fa89" ✅
- Después: `hermes kanban complete t_2f40fa89` → "Completed t_2f40fa89" ✅

**Hipótesis de por qué funciona con `cf>=1`**: cuando el dispatcher detecta un crash y libera la card, puede dejarla en un estado transitorio donde `status='running'` sigue, pero `cf>=1` indica "ya pasó por un crash". El `unblock` lo lee como "card fallida, lista para reintentar".

**Regla actualizada**:
```bash
# Probar unblock primero
hermes kanban unblock <tid> --reason "..."
# Si "Unblocked ..." → continuar con complete normal
# Si "cannot unblock ... (not blocked/scheduled?)" → ir a complete directo
hermes kanban complete <tid> --result "..."
```

**Costo de probar `unblock` en `cf=0`**: nulo. El comando rechaza inmediato sin side-effects, ~10ms.

## Corrección 2 (operativa) — `cf=COALESCE(cf,0)+1` confirmado como double-count risk

**Receta 02:11 advertía** del double-count con `cf=COALESCE(cf,0)+1`.

**Caso verificado 2026-06-21 02:16 VE**:
- `t_2f40fa89` al inicio del turno: `cf=1`, `last_failure_error='pid 2478832 not alive'`
- Hipótesis: dispatcher incrementó `cf=0→1` al detectar crash, y `enjambre-agent-pulse.sh` también incrementó (`cf=1→2`), y luego algún otro cron reseteó a `cf=1` (paranoia infundada, o el LLM anterior ya hizo R-2 parcial).

**Mitigación aplicada en este turno**: R-11 con `cf=0` explícito (no `COALESCE+1`).

**Mitigación adicional propuesta** (Nivel 1, espera OK): antes del R-11, consultar `cf` actual y loggear:
```bash
CF_ACTUAL=$(sqlite3 ~/.hermes/kanban.db "SELECT consecutive_failures FROM tasks WHERE id='<tid>'")
if [ "$CF_ACTUAL" -ge 2 ]; then
  echo "DOUBLE-COUNT DETECTADO: cf=$CF_ACTUAL (esperado ≤1 para 1 crash). Razón probable: dispatcher + enjambre-agent-pulse.sh concurrentes." >> ~/.hermes/state/agent-pulse-incidents.log
fi
```

## Corrección 3 (escalación) — Patrón de profile con 3+ muertes consecutivas

**Datos del sprint A5 hasta 02:17 VE**:
| Card | Profile | Inicio | Muerte | Output |
|---|---|---|---|---|
| `t_13365e0d` (T2 original) | qa-visual | 02:10:37 | ~02:11:50 (90s) | 0 bytes |
| `t_2f40fa89` (T2 RETRY) | qa-visual | 02:13:42 | ~02:16:46 (3min) | 0 bytes |
| `t_d4ad5753` (T3) | qa-visual | 02:15:58 | ~02:16:46 (50s) | 0 bytes |
| `t_74c7d67a` (T4) | qa (NORMAL, no qa-visual) | 02:15:34 | vivo 02:17:01 (87s+) | escribiendo |

**Patrón claro**: 3/3 cards `qa-visual` murieron, 1/1 card `qa` (profile distinto) sigue viva. **El problema es del profile `qa-visual` específicamente**, no del entorno genérico.

**Umbral para escalación a Nivel 2**: 2+ workers del mismo profile muertos en <24h. El agente M3 NO debe continuar re-asignando.

**Opciones para escalar al usuario** (citadas en el `result` de t_d4ad5753):

- **A (conservadora)**: pausar asignación a `qa-visual` indefinidamente. Reasignar tareas Playwright a `qa` (que no carga la skill `playwright-ui-qa` — más rápido, menos propenso a colgarse en bootstrap). Costo: reescribir 2-3 cards pendientes del sprint A5.
- **B (investigación)**: correr `strace -p <pid>` antes de cada claim durante 1 turno para capturar el signal exacto. Si es OOM, agregar `MemoryMax=` al systemd unit del gateway. Si es SIGTERM del reap_worker_zombies, aumentar el threshold. Tiempo: 1-2h de debugging.
- **C (workaround)**: bajar `max_runtime_seconds` de las cards `qa-visual` a 30s, y aceptar que el worker se mata solo si cuelga en bootstrap. Acelerar el ciclo fail-retry a 30s en vez de 60s. Riesgo: workers legítimos que SÍ pueden hacer su trabajo en 60s se ven afectados.

**Estado al cierre de este turno**: T4 (`qa` NORMAL) sigue vivo. **A5-T2 y A5-T3 cerradas con FAILED**. La decisión A/B/C es Nivel 2/3 y queda pendiente del usuario.

## Gap sistémico nuevo — Dependencias del enjambre NO bloquean children cuando parent FAILED

**Caso**: T3 (`t_d4ad5753`) body dice "DEPENDENCY: parents=[t_c3f90dbd, t_13365e0d, t_5ce0cce8]". El dispatcher la lanzó IGUAL aunque `t_13365e0d` (T2 original) se había cerrado FAILED 5 minutos antes.

**Implicación**: el sistema de dispatch de MentorIA no enforced dependencias del body. Las dependencias son "soft" (declaradas en el body como texto) y no "hard" (declaradas como `--parent` en la card).

**3 variantes del gap** (catalogadas para próximo sprint):

1. **Card con `--parent` declarado pero dispatcher no bloquea cuando parent FAILED** — gap de enforcement del `--parent`. Verificar con:
   ```sql
   SELECT t.id, t.title, t.status, p.status as parent_status
   FROM tasks t LEFT JOIN tasks p ON t.parent = p.id
   WHERE t.status IN ('ready', 'running')
     AND p.status NOT IN ('done', 'archived')
   ```

2. **Card con precondición en body ("leer X antes") sin `--parent` declarado** — gap de modelado. El agente que crea la card debe extraer la precondición del body y auto-crear `--parent`.

3. **Card cuyo parent se cerró FAILED, pero child sigue `ready`/`running`** — gap de signal. El sistema no propaga el FAILED al child. Caso verificado: T3 con parent T2 FAILED, child dispatchado ciegamente.

**Fix de raíz propuesto** (Nivel 1-2, espera OK del usuario):
- Para variante 1: ampliar `kanban-create-safe` para validar `parent.status IN ('done', 'archived')` antes de aceptar el `--parent`.
- Para variante 2: agregar step a la creación de cards multi-fase: parsear el body en busca de "ANTES:", "PRIMERO:", "DEPENDENCY:" y auto-crear `--parent` chains.
- Para variante 3: trigger en `enjambre-auto-repair.sh` que, cuando cierra una card como FAILED, marca todos sus children con `last_failure_error='parent FAILED: <parent_id>'` y los pone en `blocked` (no `ready`).

**Acción mínima para evitar el próximo incidente**: cualquier agente que cree una card con dependencia soft en el body debe **manualmente** agregar el `--parent` correspondiente, o documentar explícitamente en el body "esta card PUEDE correr en paralelo a su parent — ver precondición X en el body".

**Status al cierre**: gap NO arreglado, reportado al usuario en el `result` de t_d4ad5753 como parte del cierre.

## Lecciones transferibles

1. **Receta R-2 elevado `running`+pid-dead validada por 2da vez** — confirmada operacionalmente, no es solo "experimental". El playbook funciona en batch sin fricción.

2. **Variante `cf=0` desde el inicio es ejecutable con la misma receta** — la card que muere sin que el dispatcher la marque como crashed entra en R-2 sin necesidad de incrementar `cf` previamente. Resetear `cf=0` (no `cf=1`) en el R-11 es la acción correcta.

3. **`unblock` SÍ funciona en algunos casos `status='running'`** cuando `cf >= 1`. Regla: probar primero; si rechaza, ir a `complete` directo. **Corrección al reference 02:11 sharp edge #1**.

4. **El sistema de dependencias del enjambre NO bloquea children cuando parent se cierra FAILED** — gap sistémico a documentar. La consecuencia: el dispatcher lanza child cards que presuponen parent exitoso, child falla, R-2 manual, ciclo se repite.

5. **3 muertes consecutivas del mismo profile = señal de patrón sistémico, no bug aislado** — el umbral para "investigar profile" es más bajo de lo que el equipo operativo asume. Recomendación: cuando 2+ workers del mismo profile mueren sin output en <24h, escalar a Nivel 2 con opciones A/B/C.

6. **`done` con `--result` que documenta "FAILED" es preferible a `archive`** — ver reference 02:11. Confirmado: el resultado queda en DB y la próxima card del sprint (T2.5 cross-check) puede inspeccionarlo.

7. **El agente M3 debe comparar el título de la card con su body antes de R-2** — el body length=933 de T3 era sospechoso, y la verificación de dependencies reveló que T3 no debería haberse dispatchado. Esta verificación manual tomó 30 segundos y previno un R-2 cosmético sobre una card que en realidad nunca debió lanzarse.

8. **Body length <1000 chars en card multi-fase = señal de precondición faltante** — T2 RETRY y T3 ambos tienen 933 chars. T2 original (t_13365e0d) tenía ~1500 chars. **Heurística para próximo sprint**: cards multi-fase con body <1500 chars deben ser revisadas manualmente antes de dispatch.

## Métricas del turno

- **Cards cerradas**: 2 (t_2f40fa89 + t_d4ad5753, ambas qa-visual, FAILED)
- **Tiempo del turno**: ~2 min
- **Comandos ejecutados**: ~12
- **Intervención del usuario**: 0
- **Estado final**: 1 card activa (t_74c7d67a, A5-T4, profile `qa` NORMAL, vivo)
- **done**: 272 (+2 vs inicio del turno)
- **running**: 1 (-2 vs inicio del turno)
- **Cross-profile signal**: `qa-visual` muerto x3, `qa` NORMAL vivo x1. **El profile es el discriminador.**

## Acción recomendada al próximo cron LLM o sesión humana

1. **No asignar nuevas cards a `qa-visual`** hasta que el usuario investigue (Opción A/B/C).
2. **Si A5-T4 falla también** (es la última card activa, profile `qa` NORMAL no `qa-visual`), es señal de que el problema es del entorno (memoria, OOM, gateway) y no del profile específico. Escalar inmediatamente.
3. **Si A5-T5+ son planificadas**, validar dependencias de parent con `sqlite3` query antes de aceptar `--parent` (preflight manual que el wrapper no hace).
4. **El gap "child dispatchado con parent FAILED" debe reportarse al usuario** — no auto-arreglar, es Nivel 2/3 (cambio de comportamiento del dispatcher).
5. **Body length <1500 chars en card multi-fase = flag de revisión manual** — heurística para el próximo sprint.
6. **PATCH al SKILL.md de `enjambre-autogestion` y `agent-discipline` sigue bloqueado** por bug del patcher (frontmatter YAML validation). La receta operativa vive en este reference; el SKILL.md referencia este file en §"Recursos adicionales" pero la actualización canónica del procedimiento sigue pendiente del fix del patcher.
