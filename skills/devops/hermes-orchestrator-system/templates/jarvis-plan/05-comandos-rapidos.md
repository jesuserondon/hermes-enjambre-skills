# ⚡ Comandos Rápidos (plantilla)

## 🗣️ Conversación directa (Telegram)
| Si me dices... | Yo hago... |
|---|---|
| "investiga X" | ... |
| "status" | ... |
| ... | ... |

## 💻 Terminal

### Estado y diagnóstico
```bash
hermes status
hermes config show
hermes profile list
hermes mcp list
hermes cron list
hermes kanban list
hermes skills list
hermes plugins list
hermes logs --follow
hermes doctor
```

### Modelos
```bash
hermes model
hermes model set <name>
hermes login gmi
hermes login openrouter
hermes fallback list
hermes fallback add <p>
```

### MCP
```bash
hermes mcp list
hermes mcp install <name>
hermes mcp add <name> --command ...
hermes mcp test <name>
hermes mcp configure <name>
hermes mcp remove <name>
```

### Cron
```bash
hermes cron list
hermes cron create --name X --schedule "..." --prompt "..." --skills a,b
hermes cron create --name X --schedule "..." --script /path.sh --no-agent
hermes cron run <id>
hermes cron pause <id>
hermes cron resume <id>
hermes cron remove <id>
hermes cron update <id> --prompt "..."
```

### Kanban
```bash
hermes kanban list
hermes kanban list --assignee <profile>
hermes kanban show <id>
hermes kanban create "..." --assignee X --body "..."
hermes kanban create "..." --parent <id> --assignee X
hermes kanban complete <id> --summary "..."
hermes kanban block <id> "razón"
hermes kanban unblock <id> --comment "..."
hermes kanban tail <id>
hermes kanban dashboard
```

### Perfiles
```bash
hermes profile list
hermes profile create <name> --model M --toolsets t1,t2 --skills s1,s2
hermes -p <name> "hola"
hermes -p <name> skills add <skill>
hermes -p <name> skills remove <skill>
```

## 🛑 Frases que detienen
- "para" / "stop" / "cancela"
- "olvida eso" / "descarta"
- "espera, primero..."
- "Nivel 3" / "esto es crítico"

## 🔐 Reglas de seguridad
| Nivel | Acción | Cómo reacciono |
|---|---|---|
| 0 | Lectura, diagnóstico | Ejecuto ya |
| 1 | Cambios reversibles | Ejecuto + reporto + cómo revertir |
| 2 | Semi-reversibles | Te pregunto |
| 3 | Irreversible / producción | Confirmo 2 veces |
