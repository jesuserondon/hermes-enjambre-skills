# R5b Sequel — Verificación de Master con 2FA habilitado + caso real Sprint 3.3.1 v3

**Sesión origen**: Ebook Sprint 3.3.1 v3, 2026-06-18 22:00 VE.
**Referencia complementaria**: `r5b-memoria-contaminada-ebook-kaizen5.md` (caso original).

## TL;DR

R5b documenta cómo verificar credenciales contra BD antes de propagarlas. Esta reference es la versión **operativa** para master con 2FA habilitado — el caso más común que rompe flujos automatizados.

## El problema recurrente

Tengo memoria persistente con huellas de:
- `test-master-int@tms-test.com / TestPass123!` (inventado en sesión anterior)
- `jrondon@tmsve.com` con secret `HYHACO35KNTH2OBD` (correcto, pero la password NO la tengo en memoria)
- `master@tmsve.com` (este usuario **nunca existió** — alucinado)

Cada vez que necesito autenticarme como master para verificar la app, mi primer impulso es propagar credenciales de memoria. **Casi siempre están mal**. El costo: 5-15 min de debugging "por qué el login falla".

## Receta de verificación obligatoria (3 capas)

### Capa 1: Identificar usuarios REALES en BD

```bash
sqlite3 /home/jesuserondon/<proyecto>/prisma/<db>.db \
  "SELECT email, role, is2faEnabled, isActive, isEmailVerified FROM User WHERE role='master'"
```

**Esperado**: 1-3 candidatos. NO asumir cuál es "el master de test". Listar todos.

### Capa 2: Para cada candidato, validar credenciales con curl

```bash
# Probar login (sin 2FA primero)
curl -s -X POST http://192.168.1.108:3005/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"<email>","password":"<password>"}'
```

**Output esperado**:
- `{"message":"Autenticación inicial correcta","require2fa":<bool>,"requireSetup2fa":<bool>}` → usuario SÍ existe y password OK
- `{"error":"Credenciales inválidas"}` → password incorrecta, probar otra
- `{"error":"Por favor, confirme su correo..."}` → email no verificado, NO sirve para QA
- `{"error":"Su cuenta está inactiva..."}` → master no aprobó al usuario, NO sirve

**Si `require2fa=true`**: hay que pasar verify-2fa después. Ver capa 3.
**Si `require2fa=false` Y `requireSetup2fa=true`**: el usuario debe configurar 2FA primero (flujo de setup, no de login).

### Capa 3: Si requiere 2FA, generar TOTP

Para `jrondon@tmsve.com` con secret `HYHACO35KNTH2OBD` (verificado en BD):

```bash
# Opción A: usando el script reusable
python3 ~/.hermes/skills/devops/agent-discipline/scripts/gen_totp.py \
  --db /home/jesuserondon/automatizacion-ebooks/prisma/ebooks.db \
  --email jrondon@tmsve.com

# Opción B: python inline (lo que hacía en sesiones anteriores)
python3 -c "
import base64, hmac, hashlib, struct, time
secret = 'HYHACO35KNTH2OBD'
padding = '=' * ((8 - len(secret) % 8) % 8)
key = base64.b32decode(secret + padding)
counter = int(time.time()) // 30
counter_bytes = struct.pack('>Q', counter)
h = hmac.new(key, counter_bytes, hashlib.sha1).digest()
offset = h[-1] & 0x0F
code = (struct.unpack('>I', h[offset:offset+4])[0] & 0x7FFFFFFF) % 1000000
print(f'{code:06d}')"
```

**IMPORTANTE**: el TOTP es válido por 30s. Si el curl tarda >30s entre login y verify-2fa, regenerar.

### Capa 4: Verificar el flujo completo

```bash
# Test E2E: login + 2fa + /admin
rm -f /tmp/m.cookies
curl -s -c /tmp/m.cookies -X POST http://192.168.1.108:3005/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"jrondon@tmsve.com","password":"<password>"}' && echo ""

TOTP=$(python3 ~/.hermes/skills/devops/agent-discipline/scripts/gen_totp.py \
  --db /home/jesuserondon/automatizacion-ebooks/prisma/ebooks.db \
  --email jrondon@tmsve.com)

curl -s -b /tmp/m.cookies -c /tmp/m.cookies -X POST http://192.168.1.108:3005/api/auth/verify-2fa \
  -H 'Content-Type: application/json' \
  -d "{\"code\":\"$TOTP\"}" && echo ""

curl -s -b /tmp/m.cookies http://192.168.1.108:3005/api/auth/me
```

**Output esperado**: `{"id":"...","email":"jrondon@tmsve.com","role":"master","is2faEnabled":true,...}`

## Patrón "password NO está en memoria"

**Realidad operativa**: cuando un master tiene 2FA activo, su password NO está en mi memoria ni en logs. Está hasheada en BD (bcrypt). La única forma de automatizar es:

1. **Pedirle al usuario la password** explícitamente (Nivel 2/3 — reglas inmutables: NUNCA escribirla en logs).
2. **Usar test-master sin 2FA** (`test-master-int@tms-test.com` con password `MasterPass123!`) cuando `ALLOW_SKIP_2FA=true` esté en el server.
3. **Para qa-visual**: darle las cookies pre-autenticadas vía archivo, NO pedirle que haga el flow completo.

**Patrón 3 es el más común**: qa-visual recibe un script `gen-totp.py` + endpoint de test que devuelve la cookie final. Ver `agent-discipline` references sobre `playwright-ui-qa` skill.

## Tabla canónica de maestros Ebook (verificada 2026-06-18)

| Email | 2FA | Password | Uso típico |
|---|---|---|---|
| `test-master-int@tms-test.com` | NO | `MasterPass123!` | qa-visual + qa curl tests (con `ALLOW_SKIP_2FA=true`) |
| `jrondon@tmsve.com` | SÍ (secret `HYHACO35KNTH2OBD`) | [NO en memoria] | master real para validación visual manual |
| `master@tmsve.com` | — | — | **NO EXISTE** — alucinación, nunca propagar |
| `t@t.com` | NO | [NO verificado] | editor de test, NO sirve para admin |

**Lección**: solo `test-master-int@tms-test.com` y `jrondon@tmsve.com` son utilizables. Para qa automatizado: el primero. Para validación manual con 2FA: el segundo.

## Para futuros sprints con master+2FA

1. **Crear SIEMPRE `~/.hermes/skills/devops/agent-discipline/scripts/gen_totp.py`** en el profile (ya creado, verificado 2026-06-18).
2. **Body de cualquier card code-builder o qa-visual que requiera login master** debe incluir la receta de 3 capas, NO solo el email/password.
3. **Si la card va a fallar por "credenciales no funcionan"**, el worker honesto debe devolver "verifica capa 1 con sqlite" — NO asumir que el body tiene razón.
4. **Después de cada sprint que descubre un nuevo patrón de auth**, actualizar esta reference con el caso.

## Anti-patrón verificado (2026-06-18, sesión actual)

En el veredicto final del Sprint 3.3.1 v3, **traté de loguearme como `jrondon@tmsve.com` con TOTP calculado por mí**, y fallé. La razón: el TOTP tenía drift de 1 minuto entre mi cálculo y el server (por sleep entre login y verify-2fa, el counter cambió). El qa-visual pudo loguearse porque corre el flow completo en <1s.

**Lección**: cuando generes TOTP, **úsalo inmediatamente** en el mismo `bash -c` (un solo comando curl completo), no en pasos separados con sleep entremedio. Si necesitas separar, regenera el TOTP antes de cada paso.