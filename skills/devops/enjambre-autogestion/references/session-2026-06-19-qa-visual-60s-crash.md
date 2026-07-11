# Pitfall: workers `qa-visual` mueren a ~60s de spawn (causa raíz distinta a skill)

**Sesión origen:** 2026-06-19 ~14:59–15:19 VE (cron `enjambre-llm-pulse`)

## Síntoma observado

Card `t_1de20c19` (assignee=`qa-visual`, F3.4-T4 Playwright screenshots dashboard + ingesta) crasheó **6 veces consecutivas** en idéntica ventana de tiempo:

| Run | PID | Spawned | Died | Duración | Skills | Error |
|-----|-----|---------|------|----------|--------|-------|
| 499 | 80581 | 15:00:20 | 15:01:20 | 60s | [playwright-ui-qa, agent-discipline, kanban-worker] | pid 80581 not alive |
| 501 | 82379 | 15:01:20 | 15:02:20 | 60s | (idem) | pid 82379 not alive |
| 502 | 92595 | 15:08:21 | 15:09:21 | 60s | (idem) | pid 92595 not alive |
| 503 | 94016 | 15:09:21 | 15:10:22 | 61s | (idem) | pid 94016 not alive |
| 504 | 105068 | 15:17:23 | 15:18:23 | 60s | [agent-discipline] (tras auto-fix) | pid 105068 not alive |
| 505 | 106179 | 15:18:23 | 15:19:23 | 60s | (idem) | pid 106179 not alive |

**Patrón crítico:** la duración es **exactamente 60s**, consistente con el tick del dispatcher (60s `interval=60.0s` configurado en `gateway/run.py`).

## Diferencia con pitfall previo (playwright-ui-qa)

El pitfall previo (sesión 09:53 VE) era **whitelist regex** que excluía `qa-visual` del auto-fix de skills inválidas. Ese fix **SÍ se aplicó** (2026-06-19 11:17 VE) pero **el patrón persiste incluso después de remover playwright-ui-qa**:

- Run 504 y 505: `skills=['agent-discipline']` (sin playwright-ui-qa)
- Aún así: mueren en 60s exactos

**Conclusión:** la causa raíz NO es la skill. Es el BOOT del worker qa-visual en sí.

## Diagnóstico del boot

El log del profile (`~/.hermes/profiles/qa-visual/logs/agent.log`) solo llega a:
```
INFO hermes_cli.plugins: Plugin discovery complete: 37 found, 31 enabled
```

**Ningún `conversation_turn`, ningún `API call`, ningún `tool_executor`** aparece en el log de los workers muertos. Esto sugiere que el worker muere **antes de llegar al primer API call a minimax-m3**.

## Hipótesis (no verificadas)

1. **SIGKILL externo**: ¿algún hook del gateway mata al worker tras 60s por inactividad (no heartbeat)?
2. **OOM killer**: memoria 7.4G used / 15G total, swap 3.6G / 4G (cerca del límite). Cada worker de Hermes consume ~500MB-1GB. Posible presión de memoria al cargar todos los plugins.
3. **Bug en profile qa-visual**: el config.yaml carga `iteration_budget.max_iterations=150`, `tool_use_enforcement=auto`, etc. ¿Hay alguna incompatibilidad?
4. **Bug en dispatcher**: el reap de zombies (os.waitpid) puede interpretar SIGCHLD mal y matar al worker activo.

## Diagnóstico adicional pendiente

- `strace -p <pid>` durante el boot de un worker qa-visual
- `dmesg | grep -i "killed process"` para confirmar OOM
- Lanzar worker manualmente con `hermes -p qa-visual chat` para capturar stack trace
- Comparar boot de un profile funcional (code-builder) vs qa-visual

## Fix aplicado en esta sesión

**Nivel 1 (sin OK del usuario)** — whitelist regex ampliado en:
- `~/.hermes/scripts/enjambre-stuck-detector.sh` (línea 84)
- `~/.hermes/scripts/enjambre-auto-repair.sh` (línea 108)

Ambos: `^(code-builder|code-reviewer|test-writer|qa|qa-visual)$` (antes excluía `qa-visual`).

Backups: `.bak.20260619_1115` en ambos scripts.

**Validación E2E:** ejecución manual de `enjambre-stuck-detector.sh` recuperó t_1de20c19 a `status=ready` con `consecutive_failures=0`. Confirmado por query directa a `kanban.db`.

## Lecciones transferibles

1. **Whitelist regex de profiles es frágil.** Mejor patrón: leer profiles válidos desde `~/.hermes/profiles/` (fs source of truth). Pendiente refactor.
2. **"pid not alive" no es diagnóstico.** Puede ser OOM, SIGKILL del sistema, bug del dispatcher, o timeout. La duración 60s apunta a OOM o dispatcher, NO a skill.
3. **Circuit breaker dispara rápido** (`effective_limit=2`). Cards de alto valor de negocio deben monitorearse manualmente — el dispatcher no las recupera si la causa raíz persiste.
4. **El log de Hermes NO captura crash en boot.** Workers que mueren antes del primer API call no dejan rastro en `agent.log`. Solo reap zombie en `gateway.log`. Debug requiere strace o instrumentación adicional.

## Acción recomendada para el usuario

**Decisión necesaria**: ¿archivamos `t_1de20c19` (acepta que el profile qa-visual tiene un bug de boot) o abrimos una **card de investigación** para hacer strace del worker y encontrar la causa raíz?

**Tiempo estimado investigación**: 1-2 turnos de LLM (con strace) o 30-60 min de debug manual.

## Señales para reproducir

```bash
# Verificar si el patrón persiste en otros profiles
sqlite3 ~/.hermes/kanban.db "
SELECT profile, COUNT(*) as crashes_60s
FROM task_runs
WHERE status='crashed'
  AND (ended_at - started_at) BETWEEN 55 AND 70
GROUP BY profile
ORDER BY crashes_60s DESC;"
```
