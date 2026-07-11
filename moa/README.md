# MoA Preset: default

## Reference Models (jueces)
1. deepseek:deepseek-chat
2. neuralwatt:glm-5.2
3. neuralwatt:kimi-k2.6
4. neuralwatt:qwen3.5-397b

## Aggregator
minimax:minimax-m3

## Provider config requerido
```yaml
providers:
  neuralwatt:
    base_url: https://api.neuralwatt.com/v1
    api_key: ${OPENAI_API_KEY}
    api_mode: chat_completions
    key_env: OPENAI_API_KEY
    transport: openai_chat
```
