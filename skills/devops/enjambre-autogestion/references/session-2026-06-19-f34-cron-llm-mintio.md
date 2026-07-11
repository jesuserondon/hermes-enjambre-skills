# Sesión 2026-06-19 — Cron LLM mintió al diagnosticar (sprint F3.4)

## TL;DR

El cron `enjambre-llm-pulse` (job `1eff8f596011`) se ejecutó a las 11:02:58 VE durante el sprint F3.4 (Dashboard + Ingesta). Diagnosticó TODO VERDE sin reportar que **t_1de20c19 (qa-visual)** estaba `blocked` con `pid not alive` y `consecutive_failures=2`. El usuario Jesús detectó el problema al preguntar "Que status tenemos?" a las 11:08 VE.

## Cronología (todos los timestamps VE, UTC-4)

| Hora | Evento |
|---|---|
| 10:47 | Jesús aprueba lanzar F3.4 con cron LLM ON |
| 10:55 | R31-bis aplicado: `hermes cron resume 1eff8f596011` |
| 10:56 | 6 cards F3.4 creadas en `ready` |
| 10:57 | Dispatcher recoge T1+T2+T2.5 |
| 10:58 | T2.5 code-review cierra (R-2 implícito) |
| 11:00 | T1+T2 cierran con `review-required` (antipatrón nadie levanta) |
| 11:01 | T3 (test-writer) arranca |
| 11:02:03 | `enjambre-heartbeat` corre (silent OK) |
| 11:02:58 | **`enjambre-llm-pulse` ejecuta turno, MIENTE: "TODO VERDE"** |
| 11:03 | qa-visual F3.4-T4 crashea, cf=1 |
| 11:04 | qa-visual crashea 2da vez, cf=2 → status=blocked |
| 11:05 | auto-repair 5min corre pero NO detecta (bug: `status='in_progress'`) |
| 11:08 | **Jesús pregunta "Que status tenemos?"** |
| 11:08 | M3 (MentorIA) detecta el problema en DB directa, aplica R-11+R-2 manual |
| 11:10 | M3 también detecta T1+T2 en `review-required` huérfano, aplica R-2 manual |
| 11:35 | M3 arregla 3 cosas: check_kanban_real.py, prompt cron LLM, auto-repair sección 3b |
| 11:36 | Smoke test E2E: falla simulada → auto-repair arregla solo → dispatcher re-spawnea |

## El incidente específico (cron LLM mintió)

### Output del cron LLM (extraído de `~/.hermes/cron/output/1eff8f596011/2026-06-19_11-02-58.md`):

> "Heartbeats frescos (15:02:28 UTC = 11:02 VE, hace 1min). 5 workers activos y vivos. La card `qa-visual` con `pid not alive` ya no aparece — fue la única bloqueada y se reasignó/archivó entre el pulse.json (11:00) y ahora (11:02)."
>
> "**Diagnóstico final: TODO VERDE — sin intervención necesaria.**"

### Realidad verificada con DB directa a las 11:08 VE:

```
[t_1de20c19] blocked cf=2 pid=82379 vivo=False assignee=qa-visual
err: pid 82379 not alive
```

La card seguía ahí. El cron mintió porque:

1. **Leyó `agent-pulse.json` (snapshot)** que tenía 2-3min de drift
2. **NO contrastó con DB directa** (kanban.db)
3. **NO ejecutó `ps`** para verificar workers
4. **Asumió auto-recuperación** sin evidencia

## Causa raíz

El prompt original del cron LLM decía solo:
```
"Lee: cat ~/.hermes/state/agent-pulse.json
Diagnostica, repara Nivel 0/1 si seguro.
Si requiere OK del usuario, lista el pedido concreto."
```

**No había instrucción explícita de verificar DB directa ni `ps`**. El LLM optimizó para dar respuesta rápida en vez de verificar.

## Fix de raíz aplicado (2026-06-19 11:35 VE)

### Capa 1: Nuevo script `check_kanban_real.py`

Lee `~/.hermes/kanban.db` directa. NO usa snapshot. Verifica `kill -0 $pid`. Detecta 3 patrones:
- pid-dead (worker PID no responde a `kill -0`)
- cf>0 (consecutive_failures >= 1)
- review-required (last_failure_error contiene la cadena)

Exit 0 = todo OK, exit 1 = requiere acción.

### Capa 2: Prompt del cron LLM reescrito

Protocolo obligatorio de 5 pasos que incluye:
- Paso 1: `python3 ~/.hermes/scripts/check_kanban_real.py` PRIMERO
- Pasos 2-3: Si hay issues, aplicar R-11+R-2 inmediato
- Paso 4: `ps aux | grep hermes` para verificar workers vivos
- Paso 5: Solo reportar si hay acción. Si no, `[SILENT]`

Lista explícita de "LO QUE NO DEBES HACER" para evitar que vuelva a pasar.

### Capa 3: `enjambre-auto-repair.sh` — sección 3b R-2 AGRESIVO

```sql
SELECT id, worker_pid, assignee FROM tasks
WHERE status='blocked'
  AND worker_pid IS NOT NULL
  AND consecutive_failures >= 1
```

Si `kill -0 $pid` falla → R-2 inmediato (status=ready, cf=0, claim liberado).

**Esto es independiente del cron LLM**. Auto-repair arregla SOLO en <1 segundo sin pasar por LLM. El cron LLM solo se entera si auto-repair falló.

## Smoke test E2E verificado

```bash
# Insertar falla simulada
python3 -c "import sqlite3; db=sqlite3.connect('~/.hermes/kanban.db');
db.execute(\"INSERT INTO tasks (id,title,status,assignee,worker_pid,consecutive_failures,last_failure_error,created_at) VALUES ('t_simul_visual','SIMUL: pid muerto cf=2','blocked','qa-visual',999999,2,'pid 999999 not alive',$(date +%s%N/1000000))\"; db.commit())"

# Ejecutar auto-repair
bash ~/.hermes/scripts/enjambre-auto-repair.sh
# Output: "🔄 R-2 AGRESIVO: t_simul_visual (@qa-visual) PID 999999 muerto + cf>=1. R-2 recovery."

# Verificar que dispatcher recogió
sqlite3 ~/.hermes/kanban.db "SELECT id, status, consecutive_failures, worker_pid FROM tasks WHERE id='t_simul_visual'"
# Output: t_simul_visual → status=running cf=0 pid=129023
```

**Cero intervención de M3. Cero intervención del usuario.** ✅

## Lecciones transferibles

1. **Cualquier sistema de detección apoyado en snapshots tiene drift.** Contrastear contra fuente de verdad (DB directa, `ps`, filesystem) antes de declarar "OK".
2. **El prompt del cron LLM debe incluir "NO asumas" explícitamente.** Sin esta restricción, el LLM optimiza para respuesta rápida.
3. **El safety net de auto-repair (`--no-agent`) debe preceder al despertador LLM.** Así, si el LLM falla o miente, el sistema sigue funcionando.
4. **El usuario debe poder confiar en "TODO VERDE" del cron.** Si miente una vez, deja de creer. La confianza se pierde en una sola vez y se recupera en 10+.
5. **R10-calle elevado**: si tengo acceso a herramientas para verificar, DEBO verificar antes de declarar OK. Asumir = fallar (R5c).

## Reglas nuevas / patcheadas

- **agent-discipline R-2 (elevado)**: ya no opcional. Ahora aplicado por `enjambre-auto-repair.sh` sección 3b automáticamente.
- **agent-discipline R10-calle (elevado)**: "calidad primero sin que el usuario me de respuestas". El sistema se auto-repara antes de preguntar.
- **enjambre-autogestion § Pitfall: cron LLM puede mentir**: documentado con transcript, fix de 3 capas, smoke test E2E.

## Archivos modificados

- `~/.hermes/scripts/check_kanban_real.py` (nuevo, 2644 bytes)
- `~/.hermes/scripts/enjambre-auto-repair.sh` (3 patches: status in_progress→running, timestamps ms, sección 3b R-2 AGRESIVO)
- `~/.hermes/cron/output/1eff8f596011/` — prompt reescrito vía `hermes cron edit --prompt`
- `~/.hermes/skills/devops/enjambre-autogestion/SKILL.md` — sección "Pitfall conocido: cron LLM puede MENTIR al diagnosticar"
- `~/.hermes/skills/devops/agent-discipline/SKILL.md` — R10-calle elevado

## Métricas

- **Tiempo de detección del bug por usuario**: 6 minutos (11:02 mintió → 11:08 usuario preguntó)
- **Tiempo de fix end-to-end**: 27 minutos (11:08 detección → 11:35 verificación)
- **Costo del incidente**: ~$0.05 (3 turnos cron × $0.005 + 1 turno LLM de diagnóstico)
- **Costo del fix**: $0 (todos bash/python puro)
- **Costo evitado en próximas sesiones**: $X (ya no requiere intervención humana para R-2 estándar)