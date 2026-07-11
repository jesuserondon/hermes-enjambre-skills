# Operational Rules — Workarounds Migrados desde MEMORY.md

Reglas operativas que vivían en memoria persistente (ya borradas de allí) y ahora residen en este archivo de referencia de la skill `asistente-personal-workspace`. Son workarounds y reglas derivadas de incidentes reales; no son reglas inmutables del SOUL, pero el skill las consulta como referencia vinculante.

---

## R12 — Protocolo de OK explícito para email/evento/contacto

**Derivada:** 2026-06-14
**Origen:** MEMORY.md (antes «PROTOCOLO EMAILS»)

Todo email, evento de calendario o creación de contacto requiere OK explícito y consciente del usuario antes de ejecutar.

### Formas que SÍ cuentan como OK

- "OK enviar"
- "procede"
- "dale"
- "hazlo"
- "OK" seguido de instrucción clara (ej: "OK, pero ponle otro asunto")
- Emoji 👍, 👌, o ✅ **con contexto textual inequívoco** (ej: "👍 dale, envíalo")

### Formas que NO cuentan como OK

- Emoji solo (👍, 👌, ✅) sin texto acompañante
- "ajá"
- "ya"
- Asentir pasivo o seguir la conversación sin confirmar explícitamente
- "sigue" sin haber visto la preview completa

### Protocolo de presentación

Antes de pedir el OK, mostrar SIEMPRE:

- FROM (siempre `JRondon@tumentesabia.com`)
- TO / CC / BCC
- SUBJECT
- BODY completo (literal, no resumen)
- Adjuntos (si aplica)

**Lección 2026-06-14:** No ser literalista con la frase exacta «OK enviar». La regla protege contra acciones no-consentidas, no contra la forma literal de las palabras. Si hay duda razonable, mostrar de nuevo la preview y preguntar.

---

## R13 — Cuenta Workspace única

**Origen:** MEMORY.md (workaround de cuenta)

### Regla de cuenta

- **Cuenta principal y ÚNICA para Workspace:** `JRondon@tumentesabia.com`
- **`recapchasrondon01@gmail.com`** es SOLO fallback para Gemini Pro (modelo de lenguaje). NUNCA usar para Gmail, Calendar, Drive, Contacts, Tasks ni Meet.
- No mezclar cuentas. Si una operación falla con la cuenta Workspace, reportar el error; no intentar con la personal.

### Regla de attendees

- **Persona nombrada en la cita = attendee por defecto.** Si Jesús dice «agenda reunión con Fulano», Fulano va como attendee. Solo omitir si Jesús dice explícitamente «sin invitados» o «solo para mí».

### Regla de nombres

- **NO inventar nombres compuestos, segundos nombres, ni títulos.** Usar SOLO el nombre que Jesús proporciona. Si se necesita un nombre formal y Jesús no lo dio, preguntar.

---

## Quirk — `setup.py` de google-workspace no acepta `--services` ni `--format`

**Origen:** MEMORY.md (workaround técnico)

El script `setup.py` de la skill `google-workspace` tiene flags específicos. Usar flags inválidas produce errores silenciosos o fallos de autenticación.

### Flags VÁLIDOS

| Flag | Descripción |
|---|---|
| `--check` | Verificar estado actual de autenticación y scopes |
| `--check-live` | Verificar conectividad real con Google APIs |
| `--client-secret PATH` | Ruta al archivo client_secret.json |
| `--auth-url URL` | URL de autorización OAuth |
| `--auth-code CODE` | Código de autorización OAuth (PKCE) |
| `--revoke` | Revocar token actual |
| `--install-deps` | Instalar dependencias Python necesarias |

### Flags que NO existen (NO usar)

- `--services` — no implementado. Los scopes se definen vía `--client-secret` o se usan los defaults.
- `--format` — no implementado.

### Comportamiento de `--auth-url`

Cuando se pasa `--auth-url` sin una lista explícita de servicios, se usan los scopes por defecto definidos en el client_secret. Para añadir scopes adicionales, regenerar el client_secret con los scopes deseados.

---

## Mantenimiento

Este archivo es **vivo**. Si surge un nuevo workaround operativo que no califica como regla inmutable del SOUL pero que el skill debe conocer, se añade aquí siguiendo el mismo formato:

```markdown
## R{N} — Título corto

**Derivada:** YYYY-MM-DD
**Origen:** [MEMORY.md | incidencia directa | feedback de Jesús]

[Descripción clara de la regla o workaround]
```
