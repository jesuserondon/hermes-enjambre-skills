# Kanban CLI Create Command Quirks — errores verificados al crear cards

Referencia operativa del comando `hermes kanban create`. NO es un manual completo (eso está en `hermes kanban create --help`). Es una lista de errores específicos que ya cometí, con la receta correcta.

## Quirks verificados (incidentes reales)

### Q1: `--title` NO existe (2026-06-18, Ebook F3.2 HOTFIX)

**Error**: `hermes: error: unrecognized arguments: --title`

**Por qué**: el primer argumento de `hermes kanban create` es `title` como **positional argument**, no como flag. El `--help` muestra:

```
positional arguments:
  title                 Task title
```

**Receta correcta**:

```bash
# MAL:
hermes kanban create --title "Mi HOTFIX" --assignee code-builder ...

# BIEN:
hermes kanban create --assignee code-builder ... "Mi HOTFIX"
```

**Por qué pasó**: muchas CLIs modernas (git, docker, npm) usan `--title` como flag opcional. `hermes kanban` no. Asumí la convención.

### Q2: `--branch` SOLO válido con `--workspace worktree` (2026-06-18, Ebook F3.2 HOTFIX)

**Error**: `kanban: --branch is only valid with --workspace worktree`

**Por qué**: el branch se aplica al worktree. Si el workspace es `dir:` o `scratch`, no hay rama git donde poner el branch.

**Receta correcta**:

```bash
# MAL:
hermes kanban create --workspace dir:/path --branch hotfix/x --assignee ... "title"

# BIEN — opción A, con worktree dedicado (RECOMENDADO para HOTFIX):
hermes kanban create --workspace worktree --branch hotfix/<sprint>-<descriptivo> \
  --assignee code-builder ... "title"

# BIEN — opción B, sin branch (si el fix es trivial y no necesita aislamiento):
hermes kanban create --workspace dir:/path --assignee code-builder ... "title"
```

**Por qué preferí A en el HOTFIX de F3.2**: el worktree dedicado `hotfix/f32-preview-endpoint` aísla los cambios del HOTFIX de los worktrees de T1 y T2 (que ya estaban corriendo o cerrando). Si el HOTFIX tocara `src/app/(dashboard)/editor/[id]/page.tsx` mientras T1 (que también toca ese archivo) sigue vivo, hay conflicto. Branch dedicado = aislamiento.

### Q3: `hermes kanban dispatch --max N` no levanta más de 1 si los demás están bloqueados por parents (2026-06-18, Ebook F3.2)

**Síntoma**: corrí `hermes kanban dispatch --max 1` esperando levantar el HOTFIX. Reportó `{"spawned": [], "promoted": 0, ...}`. Asumí que había un bug. Pero el HOTFIX YA estaba en `running` (claim `tu-mente-sabia:<pid>`).

**Receta correcta**:

1. **Antes de `dispatch`**, verificar el estado real de la card objetivo:
   ```bash
   sqlite3 ~/.hermes/kanban.db \
     "SELECT id, status, claim_lock, claim_expires, current_run_id FROM tasks WHERE id='<id>'"
   ```
2. **Si `status='running'`**, el dispatcher ya levantó la card en un tick previo. NO re-despachar.
3. **Solo `dispatch --max 1` si `status='ready'` o `'todo'`**.

**Por qué pasó**: corrí `dispatch --max 1` 2 veces seguidas (una antes y otra después de `kanban link`). La primera lo levantó. La segunda no hizo nada. Asumí bug cuando era idempotencia normal.

### Q4: `hermes kanban link` agrega parents ADICIONALES, no reemplaza (2026-06-18, Ebook F3.2 HOTFIX)

**Trampa**: cuando hice HOTFIX parent de T2.5/T3/T4, los originales T1, T2 ya eran parents de T2.5. Asumí que `kanban link` reemplazaba. NO — `link` es **adicional**.

**Receta correcta**:

```bash
# T2.5 ya tiene parents [T1, T2]. Agregar HOTFIX como parent adicional:
hermes kanban link <hotfix_id> <t25_id>
# Ahora T2.5 tiene parents [T1, T2, HOTFIX]. Se libera cuando TODOS estén done.

# Verificar:
sqlite3 ~/.hermes/kanban.db "SELECT * FROM task_links WHERE child_id='<t25_id>';"
```

**Por qué importa**: si hubiera hecho `unlink` de T1/T2 primero para "limpiar", habría liberado T2.5 cuando HOTFIX cierre SIN verificar que T1/T2 también estén done. Rompería la cadena.

### Q5: El error real del CLI está en `error` field del JSON, no en `output` (2026-06-18, F3.2)

**Trampa**: cuando `hermes kanban` falla, el `error` field del response JSON tiene el mensaje útil, pero el `output` puede tener un traceback de Python.

**Receta correcta** (cuando el comando falla):

```bash
hermes kanban <subcommand> ... 2>&1
# Leer TANTO stdout COMO stderr. El mensaje real puede estar en cualquier lado.
```

**Caso verificado**: `kanban create --title "..."` → `output` tenía el traceback argparse, `error` tenía `"unrecognized arguments: --title"`. Si solo lees uno, diagnosticas mal.

## Plantilla HOTFIX verificada (2026-06-18, Ebook F3.2)

Para referencia futura, esta es la plantilla completa que funcionó:

```bash
# 1. Escribir body a archivo (mejor que inline por el escaping de comillas)
cat > /tmp/hotfix_body.md <<'EOF'
## Contexto

Code-reviewer de Sprint X.Y bloqueó con **N CRITICAL FAILS reales**:

1. **Gap #1**: <qué falta>
2. **Gap #2**: <qué falta>

## Evidencia verificada en disco (R5c)

\`\`\`bash
$ find <path> -name "<archivo_esperado>"
(sin resultados — confirma gap)
\`\`\`

## Lo que hay que hacer

### Fix #1: <descripción>
- Archivo: <path>
- Cambio: <qué líneas>
- Validación: <cómo probar>

## Criterios de GO

- [ ] <criterio medible 1>
- [ ] Build PASS 22/22

**Prioridad**: 10
**Profile**: code-builder
EOF

# 2. Crear card
hermes kanban create \
  --assignee code-builder \
  --priority 10 \
  --workspace worktree \
  --branch hotfix/<sprint>-<descriptivo> \
  --max-runtime 2700 \
  --created-by mentor-ia \
  --body "$(cat /tmp/hotfix_body.md)" \
  "HOTFIX <Sprint>: <resumen 1 línea>"

# 3. Enlazar como parent ADICIONAL de la cadena (NO unlink los originales)
hermes kanban link <hotfix_id> <t25_id>
hermes kanban link <hotfix_id> <t3_id>
hermes kanban link <hotfix_id> <t4_id>

# 4. NO unblock. NO dispatch manual. Esperar al daemon (60s tick).
```

## Lo que NO aprendí pero queda como tarea pendiente

- **`hermes kanban swarm`**: el subcommand existe pero no lo he usado. Parece ser para grafos multi-fase más complejos que `create`. NO documentar sin experiencia real.
- **`hermes kanban decompose`**: similar a swarm, pero sin experiencia no especular.
- **Profile-specific config overrides**: `hermes kanban create --max-retries N` existe pero no probé valores >1.