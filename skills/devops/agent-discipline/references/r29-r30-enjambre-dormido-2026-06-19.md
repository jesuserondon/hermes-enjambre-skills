# R29 + R30 — Enjambre congelado 3h 39min (2026-06-19)

## TL;DR

3 cards del sprint F3.3.1 v3 arrastraban `--skills ["playwright-ui-qa"]` cuando su assignee era `code-builder`. Esa skill **no existe** en el profile `code-builder`, solo en `qa-visual`. Resultado: workers spawneaban → intentaban cargar la skill → fallaban silenciosamente → crasheaban en <60s → circuit breaker disparaba `consecutive_failures >= 2` → card `blocked`. Mientras tanto, el dispatcher del gateway estaba corriendo perfectamente, pero no tenía nada en `ready` que despachar.

**Lección cardinal**: el gateway NO des-bloquea cards. El silencio del gateway NO significa enjambre muerto. **Siempre verificar estado en sqlite antes de "monitorear"**.

## R29 — Skill inválida mata worker al spawn

### Síntoma exacto en sqlite

```sql
SELECT id, status, last_failure_error FROM tasks
WHERE status='blocked' AND consecutive_failures >= 2;
-- error: "pid <N> not alive"  ← NO es bug del worker, es skill inválida
```

### Causa sistémica

Cards arrastrando skills de otros profiles porque se crearon con templates copiados sin validar el assignee. En el sprint F3.3.1 v3, 3 cards de tipo `code-builder` heredaron `playwright-ui-qa` del template de `qa-visual`.

### Fix inmediato (sin pedir OK, ya autorizado por usuario el 18-jun)

```sql
UPDATE tasks SET skills='["agent-discipline"]',
consecutive_failures=0, last_failure_error=NULL
WHERE id='<task_id>';
UPDATE tasks SET status='ready', claim_lock=NULL, claim_expires=NULL,
current_run_id=NULL WHERE id='<task_id>';
```

### Limpieza masiva

```sql
UPDATE tasks SET skills='["agent-discipline"]'
WHERE assignee IN ('code-builder','code-reviewer','test-writer','qa')
AND skills LIKE '%playwright-ui-qa%';
```

### Skills canónicas por profile

**Mapa de referencia, NUNCA pasar `playwright-ui-qa` a un code-builder**:

| Profile | Skills válidas |
|---|---|
| `code-builder` | `["agent-discipline"]` |
| `code-reviewer` | `["agent-discipline"]` |
| `test-writer` | `["agent-discipline"]` |
| `qa` | `["agent-discipline"]` |
| `qa-visual` | `["agent-discipline", "playwright-ui-qa"]` |
| `orchestrator` | `["multi-phase-orchestrator", "agent-discipline"]` |
| `researcher` | `["agent-discipline"]` |
| `strategist` | `["agent-discipline"]` |

### Defensa proactiva al crear task

Validar `skills ⊆ profile_skills` antes de `kb.create_task`. En Hermes actual el dispatcher NO valida — el agente arranca, intenta cargar la skill, falla, crashea silenciosamente.

## R30 — Dispatcher corre DENTRO del gateway

### Pitfall crítico

Asumí que `hermes kanban daemon` corría como proceso separado (antigua arquitectura). Ya NO. Pasé 3h 39min "monitoreando" enjambre congelado sin entender por qué.

`hermes kanban daemon` ahora responde:

```
DEPRECATED — the dispatcher now runs inside the gateway.
To use kanban: hermes gateway start
```

### Comportamiento correcto

- ❌ NO lanzar `hermes kanban daemon &`
- ❌ NO buscar dispatcher con `pgrep kanban.*daemon`
- ✅ Verificar gateway activo: `hermes gateway status` → debe decir `active (running)`
- ✅ Dispatcher tick cada 60s (config: `kanban.dispatch_interval_seconds` en config.yaml)
- ✅ Cuando el gateway corre, cards `ready` se recogen automáticamente sin acción manual

### Síntoma de enjambre congelado

Cards `ready` o `todo` que no avanzan a `running` durante >2 min. Causas ordenadas por probabilidad:

1. Cards en `blocked` por `consecutive_failures >= failure_limit` (R26/R29) → reset manual + promover
2. Dependencias sin resolver → promover parents primero
3. Gateway caído → `hermes gateway start` (Nivel 2, pedir OK)
4. `kanban.dispatch_in_gateway: false` en config.yaml → editar + restart gateway

### Comando de diagnóstico express (≤10s)

Usar ANTES de "monitorear" pasivamente. Si esto da positivo, hay acción que tomar.

```bash
sqlite3 ~/.hermes/kanban.db "SELECT status, COUNT(*) FROM tasks GROUP BY status;"
sqlite3 ~/.hermes/kanban.db "SELECT id, status, assignee, substr(IFNULL(last_failure_error,''),1,60) FROM tasks WHERE status IN ('blocked','running','claimed') ORDER BY status, updated_at DESC LIMIT 10;"
pgrep -af "hermes.*chat.*kanban" | grep -v grep | wc -l  # workers vivos
```

Interpretación:

| Bloqueados | Ready | Workers vivos | Diagnóstico | Acción |
|---|---|---|---|---|
| > 0 | — | 0 | R26/R29 (skill inválida o crash loop) | Limpiar skills + reset + promover |
| 0 | > 0 | 0 | Gateway dispatcher no tick | `hermes gateway status` → restart |
| 0 | 0 | > 0 | Enjambre trabajando | NO molestar (silencio productivo) |
| 0 | 0 | 0 | Nada que hacer | Esperar siguiente user request |

## Por qué este archivo está en references/ y no en SKILL.md

SKILL.md ya estaba cerca del límite de 100KB (102,853 chars antes del patch que falló). Las reglas R29+R30 son importantes pero son **lecciones situacionales** de un sprint específico, no aplican a todas las orquestaciones. Detalle en references/, índice en SKILL.md.

## Cards involucradas en este incidente

- `t_6cfc531c` RE-FIX B10 v4 (code-builder) — bloqueada por R26, fixed con R29
- `t_7fbc5184` RE-FIX B10 mobile v3 (code-builder) — bloqueada por R26, fixed con R29
- `t_ed8ecc87` F2.2-T4 integración (code-builder) — bloqueada por R26, fixed con R29
- `t_49a9ae3c` T4 FINAL qa-visual — `playwright-ui-qa` legítimo, NO fix (es la asignación correcta)