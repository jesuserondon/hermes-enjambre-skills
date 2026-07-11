# Hermes Native MoA — Configuración y uso

> **Actualizado**: 2026-07-10
> **Fuente**: Documentación oficial de Hermes Agent (hermes-agent.nousresearch.com/docs/user-guide/features/mixture-of-agents)

## ¿Qué es MoA en Hermes?

MoA (Mixture of Agents) es un **provider virtual nativo** de Hermes Agent. NO es algo externo — aparece como un modelo seleccionable bajo el provider `moa`.

### Cómo funciona

Cuando seleccionas un preset MoA, en cada turno:

1. Los **reference models** (jueces/asesores) corren **en paralelo**
2. Cada uno ve el **mismo contexto de conversación** completo
3. Los reference models NO ven los outputs de los otros — emiten juicio **independiente**
4. El **aggregator** ve la conversación + los análisis de todos los asesores
5. El aggregator escribe la respuesta final (con tool calls, tool-use enforcement, todo el agent loop normal)

### Diferencia clave vs el patrón de 3 workers independientes

| Aspecto | Native MoA (Hermes) | Patrón 3 workers (legacy) |
|---------|--------------------|---------------------------|
| Orquestación | Hermes maneja todo | M3 lanza 3 procesos `hermes -z` |
| Paralelismo | Real (reference models en paralelo) | Real (3 procesos independientes) |
| Contexto compartido | Sí — todos ven la misma conversación | No — cada worker necesita su propio prompt |
| Tool calls | Solo el aggregator hace tool calls | Cada worker puede usar herramientas |
| Fiabilidad | Nativa, dentro del agent loop | Propensa a errores de escaping, timeouts, zombies |
| Invocación | `/moa <prompt>` o `/model --provider moa` | `hermes -m ... -z "$(cat prompt)"` |

## Cómo configurar presets

### Via config.yaml

```yaml
moa:
  default_preset: default
  presets:
    default:
      reference_models:
        - provider: deepseek
          model: deepseek-chat
        - provider: neuralwatt
          model: glm-5.2
        - provider: neuralwatt
          model: kimi-k2.6
        - provider: neuralwatt
          model: qwen3.5-397b
      aggregator:
        provider: minimax
        model: minimax-m3
      # Opcional: acelera advisors limitando tokens de salida
      reference_max_tokens: 600
      # Temperaturas opcionales
      reference_temperature: 0.6
      aggregator_temperature: 0.4
      max_tokens: 4096
```

### Via CLI

```bash
hermes moa configure          # Configura preset default interactivamente
hermes moa configure <nombre> # Crea o actualiza preset con nombre
hermes moa list               # Lista presets
hermes moa delete <nombre>    # Elimina preset
```

### Hardware mínimo

Cada reference model es una llamada API independiente. 1 aggregator + 3 references = 4 llamadas API paralelas. La latencia del turno es la del reference model MÁS LENTO + el aggregator. Usa `reference_max_tokens: 600` para acelerar.

## Cómo invocar MoA

### One-shot (restaura el modelo anterior después)

```
/moa <prompt>
```

Ejemplo:
```
/moa Evalúa estos 6 informes de benchmarking usando los criterios RAL, PTC, ERG y CRE con puntuación 1-5. Los informes están en /home/mentoria/workspace/Estudio MOA/benchmarkin MOA/ como informe-1.md a informe-6.md
```

### Permanente (para toda la sesión)

```
/model default --provider moa
```

O desde el picker de modelos: seleccionar bajo "Mixture of Agents".

## Configuración de proveedores para Neuralwatt

Todos los modelos de Neuralwatt usan la **misma API key** y el mismo `base_url`:

```yaml
custom_providers:
  - name: neuralwatt
    base_url: https://api.neuralwatt.com/v1
    key_env: OPENAI_API_KEY    # <--- DEBE estar seteada en .env o environment
    api_mode: chat_completions
    transport: openai_chat
    # NOTA: No se pone model aquí — se especifica por preset MoA
```

**Model IDs disponibles en Neuralwatt** (verificados 2026-07-10):

| Modelo | ID | Contexto | Input/M | Output/M |
|--------|----|----------|---------|----------|
| GLM-5.2 | `glm-5.2` | 1,048,560 | $1.45 | $4.50 |
| GLM-5.2 (fast) | `glm-5.2-fast` | 1,048,560 | $1.45 | $4.50 |
| Kimi K2.6 | `kimi-k2.6` | 262,128 | $0.69 | $3.22 |
| Kimi K2.6 Fast | `kimi-k2.6-fast` | 262,128 | $0.69 | $3.22 |
| Qwen 3.5 397B | `qwen3.5-397b` | 262,128 | $0.69 | $4.14 |
| Qwen 3.5 397B Fast | `qwen3.5-397b-fast` | 262,128 | $0.69 | $4.14 |

### Verificación de conectividad

Antes de configurar un preset MoA, verificar que cada modelo responde:

```bash
# Probar un modelo específico via Neuralwatt
curl -s https://api.neuralwatt.com/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -d '{
    "model": "kimi-k2.6",
    "messages": [{"role": "user", "content": "Responde SOLO: OK"}],
    "max_tokens": 20
  }'

# Listar todos los modelos disponibles
curl -s https://api.neuralwatt.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY" | python3 -m json.tool
```

## Flujo correcto para evaluación de documentos con MoA

1. **Verificar** que todos los proveedores tienen API key seteada y responden
2. **Configurar** el preset MoA en config.yaml con los modelos deseados
3. **Preparar** los documentos: leerlos y tenerlos en contexto (los reference models ven el mismo contexto)
4. **Seleccionar** el preset MoA como modelo activo (`/model default --provider moa`)
5. **Enviar** el prompt de evaluación con criterios claros
6. Los **reference models** analizan en paralelo
7. El **aggregator** consolida en respuesta final

## Pitfalls conocidos

### ⚠️ `key_env` no está en el shell
La variable `OPENAI_API_KEY` no es accesible via `$OPENAI_API_KEY` en el terminal shell aunque Hermes la resuelva internamente desde `.env`. Para test con curl, necesita estar exportada o pasada inline.

### ⚠️ La configuración actual puede tener menos jueces de los esperados
El preset MoA `default` en `config.yaml` puede no reflejar todos los modelos que el usuario espera. Verificar siempre con `hermes moa list` o leyendo `config.yaml` antes de asumir.

### ⚠️ MoA solo funciona desde el CHAT
`/moa <prompt>` es el método correcto. `hermes -m default --provider moa -z "..."` desde terminal falla porque MoA requiere el agent loop interactivo.

### ⚠️ Documentos grandes en contexto
Los 6 informes de benchmarking suman ~200KB. El contexto de cada modelo incluye TODO el historial de la conversación + los documentos. DeepSeek y neuralwatt models tienen contextos de 128K-1M, pero los tokens de input se facturan. Presupuestar ~$0.10-0.30 por evaluación MoA completa.

### ⚠️ No simular MoA
Los reference models son llamadas API reales en paralelo. M3 NO debe simular ser 4 jueces diferentes. Si la conexión falla, reportar el error, no inventar puntuaciones multi-modelo.

## Referencias relacionadas

- `meta-orquestador-v2` → Patrón MoA pipeline canónico (para lanzamiento con workers independientes)
- `references/moa-usage-2026-07-10.md` → Uso legacy de MoA (parcialmente obsoleto - usaba zai:glm-5.2 y gemini)
- `references/moa-provider-config-2026-07-10.md` en `enjambre-autogestion` → Config legacy de providers
- `references/rubrica-evaluacion-informes-6-dimensiones.md` → Rúbrica de 6 dimensiones para evaluaciones
