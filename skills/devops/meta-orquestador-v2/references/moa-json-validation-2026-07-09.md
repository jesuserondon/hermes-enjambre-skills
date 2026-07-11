# MoA JSON Validation & Deduplication — Receta 2026-07-09

Técnicas reusables extraídas de la auditoría MoA Run 2 del 2026-07-09. Aplicar a cualquier pipeline MoA donde N fuentes LLM producen JSON y un agregador (humano o LLM) debe consolidar.

## 1. Reparación de JSON malformado por LLM

Los LLMs rompen JSON con frecuencia. Orden de intentos (parar al primer éxito):

```python
import json, re, ast

def parse_llm_json(text):
    # Intento 1: json.loads directo
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Intento 2: quote-fix (LLM escapa comillas simples en strings con grep patterns)
    try:
        return json.loads(text.replace("\\'", "'"))
    except json.JSONDecodeError:
        pass

    # Intento 3: backslash repair (LLM pone \| en grep sin escapar correctamente)
    try:
        fixed = re.sub(r'\\(?!["\\/bfnrtu])', r'\\\\', text.replace("\\'", "'"))
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # Intento 4: AST fallback (más permisivo con escapes rotos)
    try:
        s = text.replace("null", "None").replace("true", "True").replace("false", "False")
        s = s.replace("\\'", "'")
        obj = ast.literal_eval(s)
        # Reconvertir a JSON-compatible
        def to_jsonable(o):
            if isinstance(o, dict): return {k: to_jsonable(v) for k, v in o.items()}
            if isinstance(o, list): return [to_jsonable(v) for v in o]
            return o
        return to_jsonable(obj)
    except Exception:
        pass

    return None  # Todos los intentos fallaron
```

**Por qué funciona**: el LLM DeepSeek V4 produce escapes `\|` en strings que contienen grep patterns como `'trap\|flock'`. `json.loads` rechaza estos porque `\|` no es escape JSON válido. `ast.literal_eval` los acepta como escape Python válido (que es lo mismo en este caso).

## 2. Detección de zombie M3 (sintetizador que no produce output)

Síntoma: lanzas Minimax-M3 (o cualquier modelo) con timeout 1800s, el proceso queda vivo >2 min, `raw.txt` está en 0 bytes, sin error en stderr.

**Diagnóstico rápido**:
```bash
if kill -0 $M3_PID 2>/dev/null && [ $(wc -c < $RAW_FILE) -eq 0 ]; then
    echo "ZOMBIE: $M3_PID alive but 0 bytes after $(( $(date +%s) - $START_TIME ))s"
fi
```

**Receta de recovery**:
1. NO esperar más de 120s. M3 o responde rápido o no va a responder.
2. `kill -9 $M3_PID` y `pkill -f "minimax-m3.*moa-run"`
3. Caer a **síntesis programática** (Python con heurísticas transparentes)
4. **Divulgar al usuario** que se usó fallback y por qué

**Por qué M3 zombiea**: prompts con >50KB de contexto (catálogo H01-H25 + 37 hallazgos crudos) pueden exceder la ventana efectiva del modelo, que se queda generando tokens sin volcarlos a stdout.

## 3. Deduplicación contra catálogo existente (4 estrategias)

```python
import re, os

def normalize_path(p):
    if not p: return ""
    p = str(p).lower().strip()
    p = p.replace('~/', '/home/mentoria/').replace('/home/mentoria/.hermes', '')
    p = re.sub(r':\d+(-\d+)?$', '', p).rstrip('/')
    return p

def path_key(p):
    p = normalize_path(p)
    base = os.path.basename(p)
    return re.sub(r'\.(py|sh|md|json|yaml|yml|db|jsonl|env|lock)$', '', base)

def classify_finding(f, alias_to_h, pathkey_to_h, h_titles):
    """Devuelve (label, h_dup_id, reason). label ∈ {new, reinforcement, reject}."""
    src_id = f.get("provisional_id", "?")
    title = f.get("title", "")
    paths = f.get("paths", [])

    # 1. Reject
    if (f.get("impact") in ("N/A", None) or f.get("fix") in ("N/A", None) or
        f.get("confidence") == "low" or not f.get("reproduction_commands")):
        return "reject", None, "invalid fields"

    # 2. Explicit dup
    explicit = f.get("duplicate_of_existing", "")
    if explicit and explicit.upper() in alias_to_h:
        return "reinforcement", alias_to_h[explicit.upper()], f"explicit:{explicit}"

    # 3. Provisional ID match
    if src_id.upper() in alias_to_h:
        return "reinforcement", alias_to_h[src_id.upper()], f"provisional_id"

    # 4. Path match
    for p in paths:
        pk = path_key(p)
        if pk in pathkey_to_h and pathkey_to_h[pk]:
            return "reinforcement", pathkey_to_h[pk][0], f"path:{pk}"

    # 5. Title overlap (≥2 palabras de ≥4 chars)
    title_words = set(re.findall(r'[a-z]{4,}', title.lower()))
    if title_words:
        best, best_overlap = None, 0
        for h_id, h_words in h_titles.items():
            overlap = len(title_words & h_words)
            if overlap > best_overlap:
                best_overlap, best = overlap, h_id
        if best_overlap >= 2:
            return "reinforcement", best, f"title_overlap:{best_overlap}"

    return "new", None, None
```

**Cross-dedup entre fuentes** (mismo bug detectado por F1 y F2):
```python
# Antes de clasificar un "new" de F2/F3, verificar si F1 ya tiene la misma signature
sig = (tuple(sorted(set(path_key(p) for p in f.get("paths", []) if p))),
       f.get("title", "")[:40].lower().strip())
if sig in raw_signatures:
    # Es duplicate_raw entre fuentes
    classified.setdefault("cross_dup", []).append({...})
    continue
raw_signatures[sig] = (source_label, f.get("provisional_id"))
```

**Limitación conocida**: title overlap de ≥2 palabras ≥4 chars puede fusionar hallazgos genuinamente distintos que comparten términos comunes (ej: "SQLite" + "timeout" en dos contextos diferentes). Spot-check manual de hallazgos nuevos sigue siendo requerido (R33/R34).

## 4. Toolset válido para workers MoA en background

```bash
# VÁLIDO: solo "terminal" permite que el worker audite disco
hermes -t terminal --yolo -z "..." > raw.txt 2>&1

# INVÁLIDO: "read_file" no es toolset y produce zombie worker con "ignoring unknown --toolsets entries"
hermes -t terminal,read_file --yolo -z "..."  # ⚠️ ZOMBIE
```

El error exacto que produce: `hermes -z: ignoring unknown --toolsets entries: read_file` — proceso termina inmediatamente, raw.txt = 58 bytes (solo el warning).

## 5. Defaults seguros para pipelines MoA

| Parámetro | Default | Razón |
|-----------|---------|-------|
| Timeout F1/F2/F3 | 1800-5400s | 19 hallazgos tomó ~6min con F1; presupuesto generoso |
| Timeout M3 | 900s | Si no responde en 15min, no va a responder |
| Backup pre-M3 | `cp file file.bak.$(date +%Y%m%d_%H%M%S)` | timestamp en nombre evita colisiones |
| Cuarentena drafts | `hallazgos/draft-run-N/` antes de `hallazgos/H##-*.md` | drafts antes de M3, promovidos después |
| Refuerzos | `moa-run-N/consolidation/reforcements/R##.md` | no inflan contador H##, trazabilidad preservada |
| Rechazados | `moa-run-N/consolidation/rejected/X##.md` | razón documentada para audit |
| Cross-dups | `moa-run-N/consolidation/rejected/X##-cross-dup.md` | fusionados, no perdidos |

## 6. Anti-patrón: Preflight Paralysis (LECCIÓN 2026-07-09)

Síntomas (M3 puede auto-detectarlo en su narrativa):
- "let me verify auth one more time"
- "let me check toolsets again"
- "let me build an inventory first"
- "let me kill the zombie and relaunch"
- Múltiples `terminal(background=true)` matados sin haber dejado correr >60s

**Regla dura**: MÁXIMO 2 chequeos de preflight antes de lanzar:
1. Auth del provider (`hermes auth status <provider>`)
2. Model probe (`hermes -m <model> -z "Responde SOLO: OK"`)

Después de esos 2 chequeos: EJECUTAR. Si fallan, documentar y caer a fallback. NO reintentar con más preflight.

**Recovery cuando caes en preflight paralysis** (el agente mismo lo vivió 2026-07-09):
- STOP toda planificación
- Ejecutar el siguiente paso físico del pipeline (lanzar worker, escribir archivo, etc.)
- Solo después de ejecutado, evaluar resultado y decidir
- Si el usuario ya dio orden clara ("hazlo", "opción A"), EJECUTAR no preguntar
