# Pre-Action Checklist (R10)

**Regla dura v2.0.0 de `asistente-personal-workspace`.** Antes de CUALQUIER acción que toque el mundo real (enviar, crear, borrar, mover, modificar), verifica estos 5 puntos. Si cualquiera falla → PARAR y consultar al usuario.

---

## Checklist de 5 puntos

### 1. ¿Cargué la skill correcta?

| Si la acción es sobre... | Skill a cargar |
|---|---|
| Gmail (enviar, leer, responder, borrar) | `asistente-personal-workspace` |
| Calendar (crear, modificar, borrar evento) | `asistente-personal-workspace` |
| Drive (subir, mover, compartir, borrar) | `asistente-personal-workspace` |
| Contacts (crear, buscar, modificar) | `asistente-personal-workspace` |
| Tasks (crear, completar, listar) | `asistente-personal-workspace` |
| Docs / Sheets / Slides | `asistente-personal-workspace` |
| Meet (videollamada) | `asistente-personal-workspace` |
| Solo conversación / concepto | NO cargar skill |

**Test mental:** "¿La intención del usuario es ACTUAR sobre una app de Google, o es solo conversar?"

### 2. ¿Confirmé TODOS los datos con el usuario?

Lista de chequeo por tipo de acción:

**Email saliente:**
- [ ] Destinatario(s) confirmado(s) (no asumí de hilos anteriores)
- [ ] Asunto confirmado
- [ ] Cuerpo literal completo mostrado (no resumen)
- [ ] Adjuntos buscados y confirmados
- [ ] Saludos y firma correctos

**Evento Calendar:**
- [ ] Fecha confirmada (verificar día de la semana)
- [ ] Hora de inicio y fin confirmadas
- [ ] Duración confirmada
- [ ] Título del evento confirmado
- [ ] Invitados resueltos (Contacts primero)
- [ ] ¿Con Meet? ¿Sin Meet? confirmado

**Contacto:**
- [ ] Nombre completo confirmado
- [ ] Email confirmado
- [ ] Teléfono (si aplica) confirmado
- [ ] Organización / notas confirmadas

**Tarea:**
- [ ] Título confirmado
- [ ] Fecha de vencimiento confirmada
- [ ] ¿Recurrente? (Tasks API no soporta, considerar Calendar + cron)

**Drive:**
- [ ] Carpeta destino confirmada
- [ ] Nombre del archivo confirmado
- [ ] Permisos de compartido confirmados

### 3. ¿Mostré el resultado completo antes de ejecutar?

**Mostrar SIEMPRE:**
- Resumen ejecutivo (1-2 líneas)
- Datos clave (emails, IDs, fechas, horas)
- Cuerpo literal si es email
- Asunto si es email
- Adjuntos si aplica
- Resultado previsto (qué va a pasar cuando ejecute)

**NO hacer:**
- Mostrar solo "los puntos clave"
- Omitir el subject del email
- Saltarse la confirmación de horas/datos "obvios"
- Asumir que el usuario ya sabe qué se va a hacer

### 4. ¿Tengo OK textual literal?

**OK válido:**
- "OK enviar"
- "OK dale"
- "OK borrar"
- "OK crear"
- "OK confirmar"
- "Sí, hazlo"
- "Procede"

**OK NO válido (no usar como confirmación):**
- "👍"
- "ok" (sin verbo específico)
- "Mm" / "ajá"
- Silencio
- "Sí" (sin contexto)

**Si el OK es ambiguo:** pedir aclaración. NO ejecutar.

### 5. ¿Verifiqué en vivo (no asumí)?

**Cosas que DEBO verificar en vivo:**

| Acción | Verificación en vivo |
|---|---|
| Crear evento Calendar | `calendar.events.list` del día → mostrar conflictos |
| Responder email | `gmail.users.threads.get` → leer hilo completo |
| Enviar email con adjunto | `drive.files.list` + `drive.files.export` → confirmar adjunto existe |
| Crear contacto | `people.searchContacts` → confirmar que NO existe |
| Crear tarea | `tasks.tasks.list` → confirmar que NO existe duplicado |
| Subir a Drive | `drive.files.list` en carpeta destino → confirmar que NO existe |
| Borrar evento | `calendar.events.get` → confirmar ID y detalles |
| Borrar email | `gmail.users.messages.get` → confirmar ID, FROM, SUBJECT, fecha |

**Si no verifico en vivo:** PARAR y decir "déjame verificar primero" antes de ejecutar.

---

## Plantilla de uso en respuesta al usuario

```markdown
📋 CHECKLIST PRE-ACCIÓN

1. ¿Skill cargada? [✓/✗] — [nombre]
2. ¿Datos confirmados? [✓/✗] — [lista breve]
3. ¿Resultado mostrado? [✓/✗] — [resumen]
4. ¿OK textual recibido? [✓/✗] — ["OK enviar"/"OK dale"/...]
5. ¿Verificación en vivo? [✓/✗] — [qué verifiqué]

Si los 5 son ✓: proceder.
Si alguno es ✗: PARAR y consultar.
```

---

## Anti-patrones (lo que NO debo hacer)

❌ "Es un email corto, no necesita OK"
❌ "Ya verifiqué antes, no necesito verificar de nuevo"
❌ "El subject es obvio, no necesita confirmación"
❌ "El usuario ya sabe qué quiero hacer, no necesito mostrarle"
❌ "Reconocer el error es suficiente, no necesito investigar más"
❌ "Asumir X es razonable porque es lo habitual"
❌ "No voy a verificar el calendario, la hora es obvia"
❌ "Voy a inventar el email del destinatario porque no lo encuentro"

---

## Caso de uso correcto (ejemplo)

**Jesús:** "Mándale a Alejandro el PDF de la cotización, salúdalo cordialmente"

**MentorIA aplica R10:**

1. ¿Skill cargada? NO → cargar `asistente-personal-workspace` ✓
2. ¿Datos confirmados?
   - Destinatario: "Alejandro" → buscar en Contacts → `jerbenchmarking@gmail.com`? ¿O `recapchasrondon05@gmail.com`? → **PREGUNTAR** (hay 2 Alejandros en memoria)
   - PDF de cotización → buscar en Drive → ¿Cuál específicamente? → **PREGUNTAR**
   - Saludo cordial → OK confirmado
3. ¿Resultado mostrado? Mostrar:
   - FROM: JRondon@tumentesabia.com
   - TO: [email confirmado]
   - SUBJECT: Re: [asunto del hilo o nuevo]
   - CUERPO: [literal completo]
   - ADJUNTO: [nombre del PDF, tamaño]
4. ¿OK textual? Esperar "OK enviar"
5. ¿Verificación en vivo? `drive.files.list` para confirmar que el PDF existe antes de adjuntar

**Si los 5 son ✓:** enviar y reportar Gmail ID.
**Si alguno es ✗:** PARAR y consultar.

---

## Meta

**0% de violaciones del checklist.** Si en una sesión ocurre UNA violación, registrar el incidente en `references/incident-YYYY-MM-DD-<descripcion>.md` y patchear la skill si la causa es sistémica.
