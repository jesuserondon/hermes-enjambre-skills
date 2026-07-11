# Configuración de proveedores MoA (Mixture of Agents)

**Fecha:** 2026-07-10
**Propósito:** Documentar la configuración de proveedores, modelos y limitaciones del sistema MoA de Hermes Agent.

## Estructura del preset MoA en `config.yaml`

```yaml
moa:
  active_preset: default
  default_preset: default
  presets:
    default:
      aggregator:
        model: minimax-m3
        provider: minimax
      aggregator_temperature: 0.4
      max_tokens: 4096
      reference_models:
        - model: deepseek-chat
          provider: deepseek
        - model: glm-5.2
          provider: zai
        - model: gpt-5.5
          provider: openai-codex
        - model: gemini-2.5-pro
          provider: gemini
      reference_temperature: 0.6
```

## Proveedores disponibles

| Provider | Variable en .env | Modelo | Estado |
|----------|-----------------|--------|--------|
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | ✅ Funciona |
| `zai` | `GLM_API_KEY` | `glm-5.2` | ✅ Funciona |
| `openai-codex` | OAuth (via `~/.hermes/auth.json`) | `gpt-5.5` | ⚠️ Bug #5875 |
| `gemini` | `GOOGLE_API_KEY` | `gemini-2.5-pro` o `gemini-2.5-flash` | ⚠️ Posible 429 quota |
| `openai-api` | `OPENAI_API_KEY` + `OPENAI_BASE_URL` | `gpt-5.5` | ⚠️ Token OAuth no tiene scopes API |
| `minimax` | `MINIMAX_API_KEY` | `minimax-m3` | ⚠️ M3 zombie issue |

## Bug #5875: openai-codex ignora base URL personalizado

**Problema:** El provider `openai-codex` usa el endpoint hardcodeado `https://chatgpt.com/backend-api/codex` cuando `raw_codex=True`. Incluso si se configura `HERMES_CODEX_BASE_URL`, el main agent loop lo ignora.

**Impacto:** No se puede redirigir el tráfico de openai-codex a través de un proxy (ej. `openai.tmsve.com`) para evitar bloqueos geográficos.

**Referencia:** https://github.com/NousResearch/hermes-agent/issues/5875
**PR Abierto:** https://github.com/NousResearch/hermes-agent/pull/5988

**Workaround:** Para MoA reference models, los calls NO pasan por `raw_codex=True` — usan el path normal de API, que SÍ respeta `HERMES_CODEX_BASE_URL`.

## Diferencia entre openai-codex y openai-api

| Aspecto | openai-codex | openai-api |
|---------|-------------|------------|
| Autenticación | OAuth via ChatGPT Plus | API key directa (`OPENAI_API_KEY`) |
| Endpoint | `chatgpt.com/backend-api/codex` | `api.openai.com/v1` (configurable con `OPENAI_BASE_URL`) |
| Token scope | Codex backend | API chat completions |
| MoA reference | ✅ Funciona | ❌ Token OAuth no tiene scope `model.request` |

## Invocación del MoA

- **Desde Telegram/TUI:** `/moa <prompt>` — ejecuta el preset `default` por 1 turno, luego restaura el modelo anterior.
- **Desde terminal CLI:** No funciona confiablemente. `hermes -m default --provider moa -t terminal --yolo -z "prompt"` timeout por M3 zombie. Redirección stdin tampoco funciona.
- **Para cambio permanente:** `/model default --provider moa` o seleccionar preset desde el model picker.

## Limitaciones conocidas

1. **MiniMax M3 zombie** — puede lanzarse como proceso vivo, consumir 2+ min, producir 0 bytes. Recovery: `kill -9`, caer a fallback.
2. **Gemini 429 quota** — la API key gratuita de Google AI Studio tiene cuota limitada. Si falla, cambiar a `gemini-2.5-flash` como fallback.
3. **openai-codex bug #5875** — ignora custom base URL en main agent path.
4. **MoA no funciona desde terminal batch** — solo desde chat (Telegram/TUI).
