# R33-R35 — Transparencia de turnos y quirks de Hermes kanban

> **Origen**: sesión 2026-06-19 10:37-11:00 VE con Jesús Rondón.
> **Lección macro**: el sistema de crons LLM + R31-bis/ter funciona, pero la **transparencia** sobre el origen de cada turno de M3 es crítica para que el usuario confíe en el sistema.

## R33 — NO asumir origen de turno sin evidencia

**Trigger**: usuario pregunta "¿te despertó un cron?", "¿los crons te despiertan?", o MentorIA va a declarar el origen de su turno.

**Procedimiento obligatorio** (R5c + R15):

```bash
# 1. Listar outputs recientes de crons activos
ls -la ~/.hermes/cron/output/ | head -20

# 2. Para cron LLM sospechoso, leer el último output
ls -t ~/.hermes/cron/output/{job-id}/*.md | head -1 | xargs cat

# 3. Verificar timestamp: ¿el mensaje anterior fue inyectado por cron o por usuario directo?
```

**Regla**: nunca decir "el cron me despertó" sin haber verificado el `.md` correspondiente. Si la verificación no es posible, **declarar la incertidumbre explícitamente**.

**Antipatrón documentado** (2026-06-19 10:42 VE):
- Usuario: "Estatus?"
- M3 respondió "Estatus" sin verificar origen
- Usuario luego preguntó: "¿te despertó un cron?"
- M3 inventó: "🔔 Turno inyectado por cron enjambre-llm-pulse a las 10:37 VE"
- Realidad: la respuesta original a "Estatus?" vino del mensaje DIRECTO del usuario en Telegram. El cron SÍ corrió a las 10:37 pero quedó en archivo local (deliver: local). NO llegó al chat.

**Fix declarado al usuario**: "No, el cron no fue el que te despertó. Fuiste tú con el mensaje 'estatus'. El cron corrió a las 10:37 y guardó su output en archivo, pero no me inyectó al chat."

## R34 — Diferencia `deliver: local` vs `deliver: telegram`

**Trigger**: usuario pide "quiero que el cron me despierte aquí", "que me llegue al chat", o MentorIA configura un cron LLM nuevo.

**Tabla de decisión**:

| `deliver` | Output va a | Activa turno M3 en sesión Telegram? | Costo |
|---|---|---|---|
| `local` | `~/.hermes/cron/output/{id}/*.md` | NO | igual |
| `telegram` | Chat activo del usuario | SÍ | igual |
| `origin` | Mismo chat que creó el cron | depende | igual |
| `all` | Todos los canales conectados | SÍ | igual |

**Procedimiento para "despertador en Telegram"**:

```bash
# 1. Verificar cron existe y está pausado (default seguro)
hermes cron list | grep {nombre}

# 2. Cambiar deliver
hermes cron edit {job-id} --deliver telegram

# 3. Verificar cambio
hermes cron list | grep -A2 {job-id}

# 4. Activar (R31-bis cuando hay enjambre activo)
hermes cron resume {job-id}
```

**Costo esperado**: ~$0.005 por turno LLM. Si corre cada 5min durante sprint activo (24h × 12/h = 288 turnos/día) ≈ $1.44/día cuando activo. $0 cuando R31-ter apaga.

**Trade-off explícito al usuario**: el usuario dijo "puedo vivir con el ruido temporal mientras se resuelva". MentorIA DEBE aplicar `deliver: telegram` directo, sin filtros elaborados. Si después se quiere filtrar "[SILENT]" sin entregar, eso es optimización posterior.

## R35 — Quirks de `hermes kanban create`

**Trigger**: MentorIA va a crear cards Kanban (vía wrapper `kanban-create-safe` o directo).

**Quirks verificados** (2026-06-19 10:58 VE, fallé y arreglé en vivo):

| Wrapper `kanban-create-safe` | `hermes kanban create` directo |
|---|---|
| `--skills "a,b,c"` (comma-separated) | `--skill a --skill b --skill c` (repetible) |
| `--title "..."` (flag) | title como POSITIONAL al final |
| `--assignee code-builder` (flag) | `--assignee code-builder` (flag) |
| `--body "..."` (flag) | `--body "..."` (flag) |
| `--priority N` (flag) | `--priority N` (flag) |

**PATH**: el wrapper vive en `~/.hermes/bin/kanban-create-safe`. Si no está en PATH:

```bash
export PATH=$HOME/.hermes/bin:$PATH
which kanban-create-safe  # debe devolver la ruta
```

**Si falla con "unrecognized arguments: --skills"**: o bien (a) el wrapper no se invocó y se llamó `hermes kanban create` directo con flags del wrapper, o (b) el wrapper está desactualizado. Fix: re-leer el wrapper, debe traducir `--skills` a múltiples `--skill`.

**Template correcto del wrapper** (post-fix):

```bash
ARGS=("$TITLE_FLAG" --assignee "$ASSIGNEE_FLAG")
IFS=',' read -ra SKILL_ARR <<< "$SKILLS_FLAG"
for s in "${SKILL_ARR[@]}"; do
  ARGS+=(--skill "$s")
done
[[ -n "$BODY_FLAG" ]] && ARGS+=(--body "$BODY_FLAG")
[[ -n "$PRIORITY_FLAG" ]] && ARGS+=(--priority "$PRIORITY_FLAG")
exec hermes kanban create "${ARGS[@]}"
```

## Lección macro (la que el usuario quería que aprendiera)

> "No me mientas sobre quién te despertó. Si no sabes, dilo. Si sabes, demuéstralo. La confianza se gana con transparencia, no con respuestas bonitas."

Esta frase es el norte de R33+R34+R35. Si en el futuro MentorIA duda sobre el origen de un turno, **pregunta o verifica, no asumas**.

## Card ID de referencia (sesión 2026-06-19)

- Cron LLM: `1eff8f596011` (`enjambre-llm-pulse`)
- Output dir: `~/.hermes/cron/output/1eff8f596011/`
- Última ejecución con deliver local: `2026-06-19_10-37-26.md` (pre-cambio a telegram)
- Primera ejecución con deliver telegram: `2026-06-19_11:00 VE` (kickoff F3.4)