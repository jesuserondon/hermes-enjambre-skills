# Patrón 3-Layer Script-Backed (LECCIÓN 2026-06-23)

## El problema que resolvió

El cron LLM `enjambre-llm-pulse` llenó el chat de Telegram de spam:
- 47 mensajes entre 23-Jun 03:00 y 03:51 VE
- 57% truncados por max_tokens justo después de `[SILENT` (sin cerrar `]`)
- Bug: el matcher `if SILENT_MARKER in deliver_content.strip().upper()` esperaba `[SILENT]` literal, pero el LLM truncó a `[SILENT` (sin cerrar)
- El bug está en `cron/scheduler.py` de Hermes Agent (no es nuestro código)
- Resultado: 20 silenciados correctos, 27 entregas a Telegram con respuesta rota

## La solución: 3 capas independientes

```
┌──────────────────────────────────────────────────────────┐
│ CAPA 1: Script bash/python                               │
│                                                          │
│   Lee estado real (sqlite, ps, file existence)           │
│   exit 0 = "hay algo accionable, notifica"               │
│   exit 1 = "silencio, no entregar"                       │
│   NO consume tokens LLM                                  │
│   Costo: 0                                               │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│ CAPA 2: Cron `no_agent=True --deliver telegram`          │
│                                                          │
│   Ejecuta SOLO el script                                 │
│   Si exit 1: stdout vacío → scheduler no entrega         │
│   Si exit 0: stdout es el contenido base                 │
│   Costo: 0 (no LLM)                                     │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│ CAPA 3: Agente LLM (opcional)                            │
│                                                          │
│   Solo si exit 0: recibe stdout como contexto            │
│   Redacta el mensaje final con voz/humano                │
│   Si exit 1: nunca se invoca (ahorra tokens)            │
│   Costo: ~$0.10 por mensaje redactado                    │
└──────────────────────────────────────────────────────────┘
```

## Por qué funciona

1. **El script no consume tokens para decidir.** Lee `kanban.db`, ejecuta `ps`, verifica archivos. Todo bash/python. Si todo está OK, exit 0. Si nada que reportar, exit 1.

2. **El truncamiento de `[SILENT` es imposible** porque el matcher de silencio opera en bash (`exit 1`), no en LLM. El LLM nunca ve un caso de "tengo que decir SILENT pero me quedé sin tokens".

3. **El agente LLM solo redacta cuando hay algo real que decir.** Si el script dice exit 1, el LLM nunca corre. Ahorra tokens y elimina la posibilidad de respuestas rotas.

4. **Cada capa es testeable independientemente.** Script con `--dry-run`. Cron con `cron run --id`. LLM con prompt aislado.

## Recipe completa

### Paso 1: Escribir el script bash

```bash
#!/usr/bin/env bash
# Ejemplo: enjambre-pulse-v2.sh
set -euo pipefail

KANBAN_DB="$HOME/.hermes/kanban.db"

# Capa 1: decisión basada en datos
STUCK_BLOCKED=$(sqlite3 "$KANBAN_DB" \
  "SELECT COUNT(*) FROM tasks
   WHERE status='blocked'
     AND consecutive_failures >= 1
     AND started_at < strftime('%s','now') - 1800")

if [ "$STUCK_BLOCKED" != "0" ]; then
  echo "🚨 $STUCK_BLOCKED cards stuck >30min"
  exit 0  # Notifica
fi

# No hay nada que reportar
exit 1  # Silencio
```

```bash
chmod +x ~/.hermes/scripts/enjambre-pulse-v2.sh
```

### Paso 2: Crear el cron con script-backed

```bash
hermes cron create "*/5 * * * *" \
  --name enjambre-pulse-v2 \
  --script enjambre-pulse-v2.sh \
  --no-agent \
  --deliver telegram
```

**Flags clave**:
- `--no-agent`: cron sin LLM (solo ejecuta script)
- `--deliver telegram`: scheduler entrega stdout a Telegram si exit 0, no entrega si exit 1
- `--script`: ruta relativa bajo `~/.hermes/scripts/`

### Paso 3: (Opcional) Capa 3 con LLM para redactar

Si quieres que el mensaje final sea redactado por un LLM con voz humana, crea otro cron que dependa de la señal:

```bash
hermes cron create "*/5 * * * *" \
  --name enjambre-pulse-v2-llm \
  --script enjambre-pulse-v2-llm-prompt.txt \
  --deliver telegram \
  --context-from enjambre-pulse-v2
```

El script del LLM-prompt es solo texto con instrucciones; el agente del cron lo lee como contexto y redacta.

### Paso 4: Test E2E

```bash
# Test 1: estado limpio (sin nada stuck) → debe exit 1 (silent)
~/.hermes/scripts/enjambre-pulse-v2.sh
echo "exit=$?"  # debe ser 1

# Test 2: simular card stuck → debe exit 0 (notifica)
sqlite3 ~/.hermes/kanban.db "INSERT INTO tasks (id,status,started_at,consecutive_failures) VALUES ('test_stuck','blocked',strftime('%s','now')-2000,1)"
~/.hermes/scripts/enjambre-pulse-v2.sh
echo "exit=$?"  # debe ser 0
sqlite3 ~/.hermes/kanban.db "DELETE FROM tasks WHERE id='test_stuck'"

# Test 3: forzar run del cron (sin esperar al schedule)
hermes cron run enjambre-pulse-v2
```

## Aplicable a

Cualquier notifier automático donde el "qué decir" depende de estado del sistema:
- ✅ Enjambre pulse (status de workers/cards)
- ✅ Watchdog de servicios (cron vs docker, PID alive check)
- ✅ Briefing diario (qué pasó en 24h)
- ✅ Alert de recursos (disk >85%, memory >90%, etc.)
- ✅ Resumen de actividad (cards cerradas, MRs abiertas)

NO usar para:
- ❌ Lógica de negocio que requiere razonamiento (usar agente directo)
- ❌ Generación de contenido nuevo (usar agente con creatividad)
- ❌ Tareas one-shot que solo corren una vez (usar `delegate_task`)

## Métricas esperadas

| Métrica | Antes (LLM-driven) | Ahora (script-backed) |
|---|---|---|
| Costo por tick | ~$0.05-0.10 (1 API call) | $0 (solo bash) |
| Truncamiento | Posible (probado: 57%) | Imposible (exit 1 en bash) |
| Falsos positivos (spam) | Alto (47 msgs/7h) | Cero (exit 1 = silencio) |
| Latencia | 5-15s (API call) | <100ms (sqlite query) |
| Testeable | Difícil (depende de LLM) | Trivial (`--dry-run`) |
