# Sprint A1 — Ebook Audit, 2026-06-20

**Estado**: INICIALIZADO, 2/5 cards en `running`, DAG armado.

## Cards creadas

| ID | Sprint | Task | Asignee | Estado | Workers |
|---|---|---|---|---|---|
| `t_16de7d5f` | A1-T1 | Inventariar archivos | researcher | running | PID 1697073 |
| `t_98d9f88e` | A1-T2 | Comparar hashes+secrets | maintainer | running | PID 1697074 |
| `t_0d72df66` | A1-T2.5 | Code-review de T1+T2 | code-reviewer | todo (espera T1+T2) | — |
| `t_03ef56e0` | A1-T3 | Script sync-check.sh | test-writer | todo (espera T2.5) | — |
| `t_f1437636` | A1-T4 | Ejecutar + verdict | qa | todo (espera T3) | — |

**DAG** (verificado en `task_links`):
- T1, T2 sin parents (paralelas)
- T2.5 ← [T1, T2]
- T3 ← [T1, T2, T2.5]
- T4 ← [T1, T2, T2.5, T3]

## Cron de briefing al usuario

- Job: `b98aeb4193d9`
- Schedule: `*/2 * * * *` (cada 2 minutos, NO 30)
- Script: `enjambre-status-briefing.py`
- Mode: `no-agent`
- Deliver: `telegram` (al chat 1061890289)

## Gaps detectados y arreglados en la misma sesión

### Gap 1: `agent-discipline` skill NO estaba sincronizado en `maintainer` profile
- Detectado por preflight antes de crear A1-T2
- FIX: `mkdir -p ~/.hermes/profiles/maintainer/skills/devops/agent-discipline && cp ~/.hermes/profiles/code-builder/skills/devops/agent-discipline/SKILL.md ~/.hermes/profiles/maintainer/skills/devops/agent-discipline/SKILL.md`
- Razón: R29 (skill inválida mata worker)

### Gap 2: `kanban-create-safe` no en PATH
- `command not found` en primera invocación
- FIX: usar path absoluto `~/.hermes/bin/kanban-create-safe`
- Patrón persistido en `kanban-worker` §"CLI pitfalls"

### Gap 3: `kanban-create-safe` no soporta `--parent`
- T2.5, T3, T4 se crearon con `hermes kanban create` directo + preflight manual previo
- Patrón persistido en `kanban-worker` §"CLI pitfalls"

### Gap 4: `--priority high` falla (es int, no string)
- FIX: omitir `--priority` (default 0) o pasar número
- Patrón persistido en `kanban-worker` §"CLI pitfalls"

## Validaciones pre-acción ejecutadas

- ✅ R31.2.1 gateway activo (PID 4129520)
- ✅ R31.2.2 pending_notify drenado (0)
- ✅ R31.2.3 preflight OK para 5 perfiles con skills `agent-discipline,kanban-worker`
- ✅ R31.2.5 active_plan.json consistente
- ✅ R31.2.6 check_kanban_real.py → TODO VERDE
- ✅ R31-bis-smoke: card dummy `t_29cbdd8e` (E2E_VALIDATION_PIPELINE) levantó, ejecutó, cerró en <75s, archivada

## Decisión del usuario sobre cadencia del briefing

**2026-06-20 ~14:00 VE**: Jesús corrigió "cada 30 min" → "cada 2 min, me confundí".

Lección: el default conservador NO es lo que el usuario quiere durante sprints activos. Prefiere visibilidad alta. **Cita textual**: "haz el seguimiento adecuado para que no nos pase todo el día sin avanzar".

Persistido en:
- `agent-discipline` v0.9.0 → R-cron-briefing (default 2min)
- `enjambre-autogestion` v1.2.0 → cron 7 con cadencia 2min

## Verdict esperado de A1-T4

- **Exit 0** → SYNC, A2-A7 pueden iniciar
- **Exit 1** → DIVERGENT, bloqueante, esperar escalación
- **Exit 2** → ERROR de setup, reportar

Handoff format obligatorio (del body de A1-T4):
```
=== A1 SYNC AUDIT VERDICT ===
Fecha: 2026-06-20
Hora VE: <HH:MM>
Verdict: <SYNC|DIVERGENT|ERROR>
Exit code: <0|1|2>
Snapshot: /home/mentoria/workspace/Proyecto Ebook/produccion/
Server: /home/jesuserondon/automatizacion-ebooks/
Reporte: /home/mentoria/.hermes/audits/tms-ebooks/A1/sync-check-FINAL-2026-06-20.txt
Archivos idénticos: <N>
Archivos divergentes: <K>
Secrets encontrados: <S>
Recomendación: <GO a A2 | NO-GO, esperar escalación>
=== FIN HANDOFF ===
```

## Output dirs

- Auditoría: `/home/mentoria/.hermes/audits/tms-ebooks/A1/`
- Plan: `/home/mentoria/workspace/Proyecto Ebook/PLAN_AUDITORIA_PROFUNDA_2026-06-20.md`
- Mirror para workers: `/home/mentoria/workspace/Proyecto Ebook/audits/A1/` (T1, T2, T4)

## Lo que NO se hizo (siguiente fase)

A1 cerrado → A2 (Seguridad F1) si GO. Patrón idéntico: 5 cards, T1+T2 paralelas → T2.5 → T3 → T4.
