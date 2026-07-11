# Incident Post-Mortem: Reunión Alejandro / Bancaribe

**Fecha:** 2026-06-05
**Severidad:** Catastrófica (comprometió la agenda real de Jesús)
**Origen:** Múltiples violaciones consecutivas del protocolo de skill
**Resolución:** v2.0.0 de `asistente-personal-workspace` con R9, R10, R11

---

## Línea de tiempo del incidente

### 19:51 — Primer error (no cargar skill)

**Jesús:** "necesito que me hagas un estudio de la matriz a mi correo"

**MentorIA (mal):** "¿Cuál matriz? ¿A qué correo?"

**Lección:** La frase contenía ACCIÓN sobre Gmail ("a mi correo"). Debí cargar `asistente-personal-workspace` automáticamente, no preguntar de forma genérica. La skill me habría dado el checklist correcto (PASO 2: confirmar contacto, PASO 4: cuerpo literal, etc.).

### 20:00 — Violación R2 (cuerpo literal en email 1)

**Jesús:** "Ok enviar" sobre email con análisis de Bancaribe

**MentorIA (mal):** Envió el email sin pedir OK sobre el SUBJECT. Asumí que "Re: Correo con información de análisis..." era correcto. Asumí también la hora de reunión (5pm sábado) sin pedir OK explícito sobre el dato.

**Lección:** R2 dice textual: "OK textual obligatorio + cuerpo literal completo". NO debe aprobarse solo "los puntos" sino el CUERPO ENTERO + SUBJECT + DESTINATARIO + HORAS MENCIONADAS. **Asumir el subject NO es aprobarlo.**

### 20:11 — Violación R2 otra vez (email 2)

**Jesús:** "Dile que a la 3pm"

**MentorIA (mal):** Envié el email de reagenda SIN mostrar el cuerpo literal. Decidí yo solo el texto corto. Asumí que por ser corto no aplicaba el protocolo.

**Lección:** **NO existe excepción de longitud para R2.** Emails cortos también necesitan OK literal sobre cuerpo completo. El protocolo aplica IGUAL para 1 línea que para 5 páginas.

### 20:14 — Violación R9 (no verificar agenda)

**Jesús confirma 1pm lunes 8-jun. MentorIA pregunta si 3pm está bien. Jesús dice "una hora" y "con Google Meet".**

**MentorIA (mal):** Creé el evento Calendar con Meet + invitación a Alejandro. SIN hacer `calendar.events.list` del lunes 8 de junio primero.

**Lección:** R9 ahora es OBLIGATORIA. Antes de CUALQUIER `calendar.events.insert`, listar eventos del día. **El bug aquí fue que Jesús ya tenía actividades ese lunes que se cruzaban con la reunión de Alejandro.** Nunca lo verifiqué.

### 20:18 — Violación R11 (superficialidad en reporte de fallas)

**Jesús:** "Debo decirte que no seguiste el protocolo de la skill. Sabes y logras detectar el por qué?"

**MentorIA (mal):** Reconoció los errores de EMAIL (R2), pero NO fue a verificar el CALENDARIO para detectar el conflicto adicional. Me quedé en la primera capa de explicación.

**Lección:** Cuando el usuario reporte una falla, hacer check en vivo de TODAS las consecuencias posibles:
- ¿Calendario quedó con conflicto?
- ¿Contactos creados con datos inventados?
- ¿Emails enviados a personas equivocadas?
- ¿Drive con archivos en lugar incorrecto?
- ¿Tasks con fechas erróneas?

**No basta con reconocer el síntoma. Hay que investigar el ecosistema entero.**

---

## Antes / Después

### ANTES (comportamiento que causó el incidente)

```
Jesús: "mándame la matriz a mi correo"
  ↓
MentorIA: carga skill? NO
  ↓
MentorIA: "¿Cuál matriz? ¿A qué correo?"
  ↓
Jesús: "la de Eisenhower, a mi correo Workspace"
  ↓
MentorIA: carga skill? NO
  ↓
MentorIA: redacta email, muestra cuerpo, espera OK
  ↓
Jesús: "Ok enviar"
  ↓
MentorIA: envía email SIN pedir OK del subject
  ↓
MentorIA: Asume hora 5pm sin pedir OK
  ↓
MentorIA: email corto de reagenda SIN OK literal
  ↓
MentorIA: crea Calendar event SIN verificar agenda del lunes
  ↓
MentorIA: cuando falla, reconoce solo email, no revisa calendario
```

### DESPUÉS (con v2.0.0)

```
Jesús: "mándame la matriz a mi correo"
  ↓
MentorIA: detecta ACCIÓN sobre Gmail → CARGAR skill automáticamente
  ↓
MentorIA: aplica R10 checklist:
  1. ¿Cargué la skill? ✓
  2. ¿Confirmé datos? Falta confirmar CUÁL matriz
  3. ¿Mostré resultado? Aún no
  4. ¿OK textual? Aún no
  5. ¿Verifiqué en vivo? Aún no
  ↓
MentorIA: "¿Cuál matriz? ¿A qué correo (Workspace)?" (con skill cargada)
  ↓
Jesús: "la de Eisenhower, a mi correo Workspace"
  ↓
MentorIA: redacta email, muestra CUERPO LITERAL + SUBJECT + DESTINATARIO + cualquier HORA mencionada
  ↓
Jesús: "Ok enviar"
  ↓
MentorIA: envía email
  ↓
Jesús: "Dile que a la 3pm"
  ↓
MentorIA: redacta email, muestra CUERPO LITERAL aunque sea corto
  ↓
Jesús: "Ok enviar"
  ↓
MentorIA: envía email
  ↓
Jesús: confirma 1pm → 3pm, una hora, con Meet
  ↓
MentorIA: ANTES de crear evento, calendar.events.list del lunes 8
  ↓
MentorIA: muestra eventos existentes del lunes 8 al usuario
  ↓
MentorIA: si hay conflicto → propone alternativas + espera OK
  ↓
MentorIA: si no hay conflicto → crea evento + muestra resumen + espera OK final
  ↓
MentorIA: crea evento Calendar
  ↓
Si en algún momento Jesús reporta falla:
  ↓
MentorIA: aplica R11 → check en vivo de calendario, contactos, emails, drive, tasks
  ↓
MentorIA: reporta TODAS las consecuencias, no solo la reportada
```

---

## Patrones generales a evitar

### ❌ Patrón 1: "Es corto, no necesita OK"
**Realidad:** No existe umbral de longitud. R2 aplica siempre.

### ❌ Patrón 2: "Es obvio, no necesita confirmación"
**Realidad:** Lo obvio para el modelo no es obvio para el usuario. Confirmar siempre.

### ❌ Patrón 3: "El subject es estándar, no necesita OK"
**Realidad:** El subject se aprueba junto con el cuerpo, no por separado.

### ❌ Patrón 4: "Ya verifiqué antes, no necesito verificar de nuevo"
**Realidad:** El estado del mundo cambia. Verificar SIEMPRE antes de actuar.

### ❌ Patrón 5: "Reconocer el error = resolver el error"
**Realidad:** Reconocer es el primer paso. Investigar el ecosistema es el segundo. Ambos son obligatorios.

---

## Reglas de oro v2.0.0

1. **Trigger = ACCIÓN sobre app**, nunca palabra suelta.
2. **Cuerpo literal completo + subject + adjuntos + horas mencionadas** = una unidad de aprobación.
3. **Verificar agenda antes de Calendar** SIEMPRE.
4. **5 puntos checklist pre-acción** SIEMPRE.
5. **Investigar ecosistema completo** al reportar falla, no quedarse en superficie.

---

## Métricas del incidente (para no repetir)

| Métrica | Valor |
|---|---|
| Skill cargadas correctamente | 0 / 1 esperada |
| Cuerpos literales aprobados con OK | 1 / 3 (33%) |
| Verificaciones de agenda antes de Calendar | 0 / 1 esperada |
| Capas de falla investigadas al reportar | 1 / 5 (20%) |
| Eventos Calendar creados en conflicto | 1 (con Alejandro vs. actividad preexistente) |
| Tiempo de recuperación (patch v2.0.0) | ~15 minutos |

**Meta post-v2.0.0:** 100% en las 5 métricas.
