# ⏰ FASE 3 — Kanban + Cron (plantilla)

> **Objetivo:** workflows automáticos en background.

## 🧠 Concepto
- Cron LLM-driven → 1+ LLM calls por run
- Cron no-agent → 0 tokens, watchdog pattern

## 📅 Workflows propuestos

### W1. Briefing matutino — 07:00 AM diario
- **Asignado a:** ...
- **Skills:** ...
- **Acción:** ...
- **Entrega:** Telegram
- **Costo:** ...

### W2. Monitor del servidor — cada 1h
- **Modo:** no_agent
- **Acción:** revisa Docker, disco, n8n, backups
- **Entrega:** solo si hay alerta

### W3-W6. <otros workflows>
...

## 🛠️ Implementación

### Cron LLM-driven
```bash
hermes cron create --name X --schedule "..." --prompt "..." --skills a,b --deliver origin
```

### Cron no-agent
```bash
hermes cron create --name X --schedule "..." --script /path/script.sh --no-agent
```

### Kanban
```bash
hermes kanban create "..." --assignee <profile> --body "..."
```

## 🚦 Reglas del Kanban
- Una card = un objetivo claro
- Dependencies vía `--parent`
- Heartbeats solo si >5 min
- Review-required para producción

## ✅ Checklist Fase 3
- [ ] ...
