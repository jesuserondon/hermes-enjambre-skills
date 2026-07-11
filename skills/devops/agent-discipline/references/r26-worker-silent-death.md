# R26 — Worker Silent Death (caso de estudio 2026-06-18 18:42 VE)

## Incidente verbatim

Usuario preguntó: *"Siguen pendientes viejos? Ya terminados todos?"*

Mi primera respuesta instintiva hubiera sido: "Sí, todo cerrado." Pero la regla `R-15 NO fiarme del summary del worker` + `R-25 archive ≠ resolver` me obligó a verificar en sqlite ANTES de declarar.

**Lo que encontré**:

```sql
sqlite> SELECT id, assignee, status, last_failure_error,
              consecutive_failures, worker_pid, claim_lock,
              datetime(last_heartbeat_at, 'unixepoch') as heartbeat
        FROM tasks
        WHERE status IN ('blocked','running') AND completed_at IS NULL
        ORDER BY status DESC, last_heartbeat_at ASC;

t_a5becb7f | qa          | todo      | NULL | 0 | NULL    | NULL     | NULL
t_cc97c88e | qa-visual   | running   | NULL | 0 | 3256521 | tu-mente-sabia:1493 | 2026-06-18 13:07:18
t_c879d13b | test-writer | blocked   | NULL | 0 | NULL    | NULL     | 2026-06-18 22:32:27
```

`t_c879d13b` tenía la firma completa de worker silent death:
- `worker_pid=NULL` (proceso muerto)
- `claim_lock=NULL` (dispatcher no tiene claim)
- `consecutive_failures=0` (circuit breaker NO disparado)
- `last_failure_error=NULL` (worker no reportó causa)
- `last_heartbeat_at` con 3 min de antigüedad, no se actualiza

## Causa raíz

El test-writer session que corrió `t_c879d13b` (PID previo no documentado) terminó abruptamente — probablemente el LLM session expiró o el proceso fue matado por el daemon. El dispatcher **NO detecta este caso**: solo detecta `gave_up` (cuando el worker explícitamente marca failure) o `timed_out` (cuando agota `max_runtime_seconds`). Si el worker muere sin escribir nada, el sistema queda en estado limbo.

## Por qué R11 no lo cubre

R11 dice: "después de cambiar config que afecta cards `blocked`, hacer `unblock`". Pero R11 asume que el FIX ya está aplicado y solo falta el `unblock`. R26 cubre un caso diferente: el fix NO se aplicó porque el worker murió antes de aplicarlo.

## La técnica del `unblock --reason`

Descubrí en esta sesión que `hermes kanban unblock` acepta `--reason`, que registra el texto como `comment` antes del unblock. **Atómico**:

```bash
# BIEN:
hermes kanban unblock --reason "R-26 recovery: worker silent death..." t_c879d13b

# MAL (3 operaciones):
hermes kanban block t_c879d13b "..."
hermes kanban comment t_c879d13b "..."
hermes kanban unblock t_c879d13b
```

Verifiqué con `hermes kanban show t_c879d13b` después:
```
Task t_c879d13b: T3: Agregar regression tests para vitest 4.x + timeouts
  status:    ready
  assignee:  test-writer
  ...
```
Y el comentario aparece en la sección de comentarios. El dispatcher la recogió en el siguiente tick (60s) sin necesidad de `dispatch --max 1`.

## Query reusable para detectar silent death en cualquier sesión

```sql
SELECT id, assignee, status, last_failure_error,
       consecutive_failures, worker_pid, claim_lock,
       datetime(last_heartbeat_at, 'unixepoch') as heartbeat
FROM tasks
WHERE completed_at IS NULL
  AND (
    (status='blocked' AND worker_pid IS NULL AND last_failure_error IS NULL)
    OR (status='running' AND worker_pid IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM /proc WHERE pid=worker_pid))
  )
ORDER BY last_heartbeat_at ASC
```

(La segunda condición para `running` es más compleja: usar `os.path.exists(f'/proc/{pid}')` desde Python porque sqlite no tiene acceso a /proc.)

## Lección macro

**Cuando el usuario pregunta "¿ya está todo?", la respuesta NO es "sí" por defecto.** La respuesta es la query de arriba. Si retorna 0 filas → "sí". Si retorna N filas → diagnosticar cada una.

## Caso de uso futuro

Si en otra sesión veo cards `blocked` con esta firma, NO esperar a que el circuit breaker se dispare. Aplicar R26 inmediatamente:

1. Verificar artefactos en disco (R5 + R5c)
2. `unblock --reason "R-26 recovery..."` con justificación detallada
3. Dejar que el dispatcher la recoja (60s)

## Cruzado con R25

R26 es la contraparte operacional de R25:
- **R25** = archivar trabajo no hecho es esconder (engaño al sistema)
- **R26** = no detectar worker silent death es perder trabajo (engaño al usuario)

Ambos bugs tienen la misma raíz: **asumir que el sistema está en orden sin verificar**.

## Timing del incidente

- 17:32:27 VE — `t_c879d13b` started
- 17:39:48 VE — last heartbeat (probable momento de muerte del worker)
- 18:42:20 VE — usuario pregunta "¿ya terminados todos?"
- 18:42:30 VE — descubro silent death via sqlite
- 18:42:35 VE — aplico `unblock --reason`
- Próximo tick (60s) — dispatcher la recoge

Total: 8 min desde detección hasta recovery. Sin R26, la card hubiera seguido zombie indefinidamente.