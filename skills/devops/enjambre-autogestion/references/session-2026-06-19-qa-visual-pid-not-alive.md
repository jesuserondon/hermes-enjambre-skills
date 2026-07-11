# Pitfall: `qa-visual` queda fuera del auto-fix de skills inválidas

**Sesión origen:** 2026-06-19 ~09:53–10:04 VE (cron `enjambre-llm-pulse`)

## Síntoma observado

Card `t_49a9ae3c` (assignee=`qa-visual`, skills=`["agent-discipline","playwright-ui-qa"]`) crasheó 2 veces consecutivas:

- run #479 pid 1035: `crashed — pid 1035 not alive`
- run #481 pid 2538: `crashed — pid 2538 not alive`
- dispatcher: `gave_up failures=2 effective_limit=2`

El cron `enjambre-stuck-detector.sh` (corre cada 5 min) tiene esta rama de auto-fix:

```bash
if [[ "$assignee" =~ ^(code-builder|code-reviewer|test-writer|qa)$ ]] \
   && [[ "$skills" == *"playwright-ui-qa"* ]]; then
    # limpia skill inválida + unblock + ready
fi
```

**Bug**: el whitelist regex excluye `qa-visual`. Aunque el script loguea el caso, no repara. La card queda `blocked` esperando R-2 manual.

## Recovery aplicado (R-2 — código verificado en disco)

1. `hermes kanban show t_49a9ae3c` → confirmar workspace vacío pero código verificado en `/home/jesuserondon/automatizacion-ebooks/src/components/admin/AppShell.tsx` (post-fix t_6cfc531c).
2. `sqlite3 ~/.hermes/kanban.db "UPDATE tasks SET status='ready', consecutive_failures=0, last_failure_error=NULL, claim_lock=NULL, claim_expires=NULL, worker_pid=NULL WHERE id='t_49a9ae3c'"`
3. Dispatcher pickeó la card y corrió run #482 → completado con summary "B10 mobile confirmado".

## Fix recomendado (Nivel 1, hacer en próximo turno)

Parchar `~/.hermes/scripts/enjambre-stuck-detector.sh` línea ~84:

```bash
# ANTES (excluye qa-visual):
if [[ "$assignee" =~ ^(code-builder|code-reviewer|test-writer|qa)$ ]] && [[ "$skills" == *"playwright-ui-qa"* ]]; then

# DESPUÉS (incluye qa-visual):
if [[ "$assignee" =~ ^(code-builder|code-reviewer|test-writer|qa|qa-visual)$ ]] && [[ "$skills" == *"playwright-ui-qa"* ]]; then
```

Misma corrección aplica a `enjambre-auto-repair.sh` sección #4 (mismo whitelist).

## Lecciones transferibles

1. **"pid not alive" no significa skill inválida** — significa que el proceso del worker fue terminado (SIGKILL/OOM/sistema). El reintento puede fallar de nuevo si la causa raíz es memory pressure o falta de dependencias del profile. Antes de auto-fix de skill, verificar:
   ```bash
   dmesg | tail -20 | grep -i "killed process"
   free -h
   ```
2. **Whitelist regex de profiles** es un patrón frágil. Mejor patrón: leer profiles válidos desde `~/.hermes/profiles/` (fs source of truth) en vez de hardcodear la lista en cada script.
3. **Dispatcher auto-falla rápido** con `effective_limit=2`. Si una card tiene valor de negocio alto, NO confiar en que el dispatcher la recuperará — el LLM-pulse debe intervenir.

## Señales para reproducir

```bash
sqlite3 ~/.hermes/kanban.db \
  "SELECT id, assignee, consecutive_failures, last_failure_error \
   FROM tasks WHERE status='blocked' \
   AND last_failure_error LIKE '%not alive%' \
   AND assignee NOT IN ('code-builder','code-reviewer','test-writer','qa')"
```

Si la query devuelve filas → gap activo.