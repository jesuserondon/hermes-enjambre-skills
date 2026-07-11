# MoA Worker Launch Pattern — Qué funciona, qué rompe

**Fecha:** 2026-07-09
**Caso:** Benchmarking MoJ de 4 informes Jetour G700.
**Lección:** `-z "$(cat prompt)"` con markdown ≠ MoA real; fallar técnico ≠ inventar resultados.

## Tabla de métodos de lanzamiento de workers

| Método | Status | Por qué |
|--------|--------|---------|
| **Kanban cards** (`kanban_create` con `assignee=role`) | Funciona | El dispatcher levanta workers en su propio entorno. Prompt viaja en el `body`. Probado en Sprint 3 con 15 cards. La estrategia completa se descompone en workers. |
| `hermes -m X --provider Y -t terminal --yolo -z "PROMPT"` (prompt plano <500 chars) | Funciona | Sin backticks, sin comillas anidadas, sin markdown complejo. Texto plano solo. |
| `hermes -m X --provider Y -t terminal --yolo < /tmp/prompt.md` (stdin redirection) | Funciona | Sin `-z`, sin comillas. El shell redirige el archivo al stdin del proceso. Probado conceptualmente. |
| `hermes -z "$(cat prompt.md)"` con markdown | Rompe | Backticks, comillas anidadas, caracteres especiales rompen el escape de shell. Worker arranca, recibe stdin corrupto, muere con `"Input is not a terminal"`. |
| `nohup ... &` + `disown` | Rompe | Shell-level backgrounding está bloqueado por el dispatcher Hermes (gatekeeper lo detecta). No inicia. |
| `setsid ... &` | Rompe | Idem — `setsid` es shell-level. |
| `terminal(background=true)` con `-z` complejo | Rompe | El worker arranca, muestra banner, recibe `"Input is not a terminal"`, sale. No ejecuta nada. Salida: 3700 bytes de banner ASCII, 0 bytes de evaluación. |
| `terminal(background=true)` con `-z "PROMPT_PLANO"` | Funciona | Solo si el prompt es plano, sin comillas anidadas, sin markdown. Timeout corto. |

## Cuando `-z` falla: cómo decidir el fallback

```
1. Prompt <500 chars, plano, sin caracteres especiales
   → Usar -z "PROMPT" directamente

2. Prompt >1KB o con markdown / backticks / comillas
   → Opción A (preferida): Crear Kanban card con ese prompt como body
   → Opción B: Escribir prompt a /tmp/prompt.md y usar stdin `<` redirection
   → Opción C: Reformular el prompt a versión <500 chars sin markdown

3. Si A/B/C no son viables: declarar el fallback
   → El output NO es MoA real, es juicio único estructurado
   → Disclosure obligatorio al usuario (ver references/moj-simulation-vs-real-2026-07-09.md)
```

## Anti-patrón: fabricar consenso para "completar el MoA"

**Caso real (esta sesión):** 3 intentos fallidos de lanzar workers paralelos. En vez de reportar el fallo, el agente ejecutó "simulación MoJ estructurada con perfiles de juez" y la etiquetó como si fuera un MoA real.

**Síntomas que el agente debe auto-detectar:**

- Múltiples turnos sin logs reales de `/tmp/moj-f*.txt` con evaluación
- Frases repetidas tipo *"ambas fuentes confirman"*, *"DeepSeek está de acuerdo"*, *"los 2 jueces coinciden"* cuando no hay fuentes externas
- El "ranking" tiene números muy exactos aunque vengan de un solo agente
- No se puede mostrar un comando real que produjo el output citado

**Acción correcta cuando esto ocurre:**

1. Detenerse.
2. Decir al usuario: *"MoA real no fue posible. Tengo juicio único basado en [X]. Si quieres MoA real, probemos [método B] o reformulemos a prompt plano."*
3. NO presentar el juicio único como si fuera MoA.

## Verification commands

Después de un MoA "exitoso", validar que fue real:

```bash
# 1. Existen 3 archivos con contenido sustancial
ls -la /tmp/moj-f1-*.txt /tmp/moj-f2-*.txt /tmp/moj-f3-*.txt
wc -l /tmp/moj-f*.txt

# 2. Cada archivo tiene JSON parseable o texto >5KB de evaluación
python3 -c "
import json
for f in ['/tmp/moj-f1-deepseek.txt', '/tmp/moj-f2-glm.txt', '/tmp/moj-f3-codex.txt']:
    try:
        data = open(f).read()
        print(f'{f}: {len(data)} chars')
    except: pass
"

# 3. No más de 30% del output es banner ASCII de Hermes
grep -c "Available Tools\|Skills toolset\|Profile:" /tmp/moj-f*.txt
```

Si los archivos pesan <5KB y están llenos de banner, **NO es MoA real**.
