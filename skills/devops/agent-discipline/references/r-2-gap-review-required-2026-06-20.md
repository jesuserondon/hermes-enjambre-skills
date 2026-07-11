# R-2 GAP — `review-required` con handoff limpio no se auto-promueve (2026-06-20)

**Origen**: sesión de auditoría profunda del proyecto Ebook (`/home/mentoria/workspace/Proyecto Ebook/PLAN_AUDITORIA_PROFUNDA_2026-06-20.md`). Sprints A1, A2, A3 ejecutados en una sola sesión (4h 30min de wall-clock, 9:34 PM → 1:58 AM VE).

## Síntoma

Worker completa su trabajo, escribe un comentario de handoff estructurado con `deliverable` / `changed_files` / `evidence`, y reporta `status=blocked` con `outcome=review-required` siguiendo el contrato R31 (cada T cierra con un handoff que T+0.5 revisa). El dispatcher NO promueve automáticamente — espera que la card T(N+0.5) salga de `todo` a `running` y la desbloquee.

**Pero el worker que creó T(N+0.5) ya terminó su T(N)**. La card queda `blocked` indefinidamente. Sin intervención del agente M3 (R-2 manual), la cadena se traba.

## Reproductor verificado 4+ veces en una sesión

| Sprint | Card | Worker | Deliverable | Patrón |
|---|---|---|---|---|
| A1 | `t_f1437636` (T4) | qa | `MASTER-A1-FINAL-2026-06-20.md` (4.3KB) | handoff "verdict: DIVERGENT, necesito rsync correctivo" |
| A2 | `t_3b01e91b` (T2) | test-writer | `A2-T2-test-cases.md` (13.1KB, 25 test cases OWASP) | handoff "review-required" con JSON de distribución |
| A2 | `t_a50aba73` (HOTFIX 21) | code-builder | `evidence/A2-21-rate-limit.log` (11/11 tests pass) | handoff "11/11 pass, revisar si Map es suficiente" |
| A3 | `t_0f607cb5` (T2) | test-writer | 4 fixtures .docx + `A3-T2-fixtures.md` (15.8MB total) | handoff con MD5 hashes + verificaciones |

**Tiempo perdido por cada R-2 manual**: ~30-60s (verificar evidencia en disco + UPDATE + unblock + complete con `result` citando la evidencia).

## Query de detección (extender `enjambre-auto-repair.sh` sección 3b)

```sql
SELECT id, assignee, substr(title,1,60)
FROM tasks
WHERE status='blocked' AND (
  last_failure_error LIKE '%review-required%' OR
  EXISTS (SELECT 1 FROM task_events
          WHERE task_id=tasks.id
          AND kind='blocked'
          AND payload LIKE '%review-required%')
)
AND datetime(created_at, 'unixepoch') > strftime('%s','now','-7200')  -- solo cards <2h
```

**Por qué limitar a 2h**: pasado ese tiempo, el contexto del sprint puede haber cambiado (fase cerrada, plan reemplazado) y un auto-fix silencioso podría promover algo obsoleto.

## Criterio para R-2 manual sin pedir OK (Nivel 0/1, R10-calle elevado)

Antes de aplicar `hermes kanban unblock` + `complete` sobre una card `review-required`, el agente M3 DEBE verificar:

1. **Path del deliverable existe y pesa >5KB** (rechaza deliverables triviales como "0 tests diseñados")
2. **Verificación rápida del contenido** (`head` para MD, `file` para fixtures/binarios, `sqlite3` para DB) coincide con lo que el worker declara en su handoff
3. **La card NO toca código de producción** (no es un HOTFIX, no modifica `src/`)
4. **El comentario JSON del handoff tiene `deliverable` o `changed_files` apuntando a path verificable**

Si 1+ falla → escalar al usuario con la evidencia disponible y opciones A/B/C (re-abrir la card, archivarla, pedir más info).

## Fix de raíz propuesto (Nivel 1, espera OK explícito)

Agregar a `enjambre-auto-repair.sh` (después de sección 3b):

```bash
# Sección 3c — R-2 con verificación de evidencia (NUEVO 2026-06-20)
REVIEW_REQUIRED_BLOCKED=$(sqlite3 "$DB" "
  SELECT id FROM tasks
  WHERE status='blocked' AND (
    last_failure_error LIKE '%review-required%' OR
    EXISTS (SELECT 1 FROM task_events
            WHERE task_id=tasks.id
            AND kind='blocked'
            AND payload LIKE '%review-required%')
  )
  AND datetime(created_at, 'unixepoch') > strftime('%s','now','-7200')
")

for tid in $REVIEW_REQUIRED_BLOCKED; do
  # Verificar que existe deliverable en el último comment
  HAS_DELIVERABLE=$(sqlite3 "$DB" "
    SELECT COUNT(*) FROM task_comments
    WHERE task_id='$tid'
    AND (body LIKE '%deliverable%' OR body LIKE '%changed_files%' OR body LIKE '%evidence%')
    AND created_at = (SELECT MAX(created_at) FROM task_comments WHERE task_id='$tid')
  ")

  if [[ "$HAS_DELIVERABLE" -ge 1 ]]; then
    # Auto-R-2 con log de la evidencia
    sqlite3 "$DB" "UPDATE tasks SET consecutive_failures=0, last_failure_error=NULL WHERE id='$tid'"
    hermes kanban unblock "$tid" >/dev/null
    hermes kanban complete "$tid" --result "AUTO-R2 (review-required con deliverable verificado)" >/dev/null
    echo "AUTO-R2 applied: $tid (review-required, deliverable found)"
  else
    echo "ESCALATE: $tid (review-required sin deliverable verificable)"
  fi
done
```

**Riesgos del fix**:
- Falso positivo: worker declara `deliverable` en comment pero el archivo NO existe → R-2 promueve fantasma. Mitigación: el script debe verificar `test -e <path>` antes de promover.
- Drift: el path declarado puede ser de un sprint anterior ya cerrado → R-2 promueve obsoleto. Mitigación: límite de 2h en la query.
- Race con supervisor humano: si T2.5 (code-reviewer) está corriendo en paralelo, R-2 puede promover antes de que T2.5 escriba su review. Mitigación: si `parent_id` está en `running` o `ready` y existe card T2.5 correspondiente, NO promover.

## Estado al cierre de la sesión 2026-06-20

- **NO aplicado** (Nivel 1, espera OK explícito)
- Razón: la frecuencia del gap es 1 vez por sesión típica (no es emergencia), y el R-2 manual del agente M3 tarda 30-60s, asumible
- La prioridad SUBE si el patrón se materializa en 5+ cards de una sesión, o si la sesión es unattended (cron LLM sin M3 humano)

## Lección transferible

Un sistema que tiene un "contrato de handoff" (R31: cada T cierra con handoff que T+0.5 revisa) debe tener también un "rescatador de handoffs" — alguien que verifica la cadena y promueve si el siguiente T no llega. Sin ese rescatador, el contrato se rompe silenciosamente y el usuario descubre el gap por ausencia de avance, no por error visible.

Patrón análogo: en CI/CD, un `webhook` que dispare la siguiente etapa cuando la anterior cierra. Aquí, el equivalente sería un cron LLM (`enjambre-llm-pulse`) que detecte "T terminó pero T+0.5 no se mueve" y aplique R-2 con verificación de evidencia.

Ver también:
- `references/r-2-elevado-2026-06-19.md` — versión original del R-2 (auto-repair sección 3b)
- `~/.hermes/skills/devops/agent-discipline/SKILL.md` §R-2 elevado — entrada actualizada
