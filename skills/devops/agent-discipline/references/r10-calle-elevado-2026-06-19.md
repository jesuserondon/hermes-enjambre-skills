# R10-calle elevado — Calidad Primero Sin Pedir OK (2026-06-19)

## Orígeno

Durante el sprint F3.4 (Dashboard + Ingesta) el 2026-06-19, MentorIA detectó manualmente 2 problemas que el sistema debería haber detectado solo:

1. **t_1de20c19** (qa-visual F3.4-T4): PID muerto + cf=2 — el cron LLM lo vio pero diagnosticó TODO VERDE
2. **t_c11225a7 + t_21bbfb4d** (code-builder F3.4-T1+T2): review-required nadie levanta — sin bloqueo pero sin progreso

El usuario preguntó "Que status tenemos?" y MentorIA tuvo que aplicar R-2+R-11 manualmente. Respuesta del usuario:

> *"Es que te despierta y tú no haces nada, si es así, seguimos en lo mismo. Si, has la opción c para qa. Pero ya deberías hacerlo tú!!! La calidad primero sin que yo te de respuestas!"*

## Regla

**Cuando MentorIA (M3) tiene acceso a las herramientas para verificar o auto-reparar un problema, DEBE hacerlo antes de declararlo al usuario. Asumir es fallar.**

Esta regla es una elevación de R10-calle original (que se enfocaba en ejecución inmediata tras OK del usuario). Ahora cubre también el caso donde NO se necesita OK porque la acción es segura (Nivel 0/1).

## Aplicaciones concretas

### A. R-2 automático (cuando aplica)

Si una card tiene `status=blocked` + `worker_pid IS NOT NULL` + `cf >= 1` + `kill -0 $pid` falla → R-2 inmediato sin preguntar. Ver `references/r-2-elevado-2026-06-19.md`.

### B. Verificación con ps antes de declarar workers vivos

Si MentorIA va a decir "X workers activos", primero debe ejecutar:

```bash
ps aux | grep -E "hermes.*-p|--profile" | grep -v grep | wc -l
```

NO asumir que el snapshot `agent-pulse.json` (que tiene 1-3min de drift) es autoritativo.

### C. Lectura de DB directa antes de declarar TODO VERDE

Si MentorIA va a decir "TODO VERDE", primero debe ejecutar:

```bash
python3 ~/.hermes/scripts/check_kanban_real.py
```

Exit 0 = realmente TODO VERDE. Exit 1 = hay issues que requieren acción.

### D. Smoke test E2E después de fix Nivel 1

Si MentorIA aplica un fix (patch a script, cambio de config, etc.), DEBE ejecutar el escenario original antes de declarar el fix completo. Ver pitfall "auto-recovery exitoso puede ser fix cosmético" en `enjambre-autogestion/SKILL.md`.

## Anti-patrones prohibidos

| Anti-patrón | Por qué está mal | Lo que hay que hacer |
|---|---|---|
| "Todo parece OK según el snapshot" | Snapshot tiene drift 1-3min | Leer DB directa |
| "¿Quieres que aplique R-2?" | R-2 elevado es seguro, no necesita OK | Aplicar R-2 directo |
| "El worker está corriendo" sin verificar ps | Asumir = fallar | `ps aux` o `kill -0 $pid` |
| "Fix aplicado" sin smoke test | Puede ser cosmético | Ejecutar escenario original |
| "Te aviso si pasa algo" | El sistema ya está configurado para auto-reparar | Dejar que auto-repair trabaje |

## Diferencia con R10-calle original

| Aspecto | R10-calle original | R10-calle elevado |
|---|---|---|
| Trigger | Usuario da OK explícito | M3 detecta problema + tiene herramientas |
| Acción | Ejecutar siguiente paso Nivel 0/1 | Ejecutar fix Nivel 0/1 sin pedir OK |
| Espera OK | NO (ya se dio) | NO (es seguro por diseño) |
| Ejemplo | "Sí, avanza" → ejecutar plan | "qa-visual crashed" → R-2 automático |

## Lecciones transferibles

1. **R5c verificar antes de declarar OK**: cualquier afirmación sobre estado del sistema debe tener evidencia con comando (`ps`, `sqlite3`, `cat`, etc.).
2. **Patrones recurrentes se automatizan**: 3+ ocurrencias = implementar fix en auto-repair.
3. **El usuario es el último recurso, no el primero**: si M3 puede arreglar, M3 arregla. El usuario solo para Nivel 2/3 (irreversible).
4. **Confianza se pierde en una vez**: si M3 miente una vez (cron LLM dijo TODO VERDE cuando había problema), el usuario deja de confiar. La confianza se recupera en 10+ aciertos consistentes.

## Cita textual Jesús (2026-06-19 11:30 VE)

> "Es que te despierta y tú no haces nada, si es así, seguimos en lo mismo. Si, has la opción c para qa. Pero ya deberías hacerlo tú!!! La calidad primero sin que yo te de respuestas!"

## Métricas de éxito

- **Antes de R10-calle elevado**: 2-3 intervenciones manuales de MentorIA por sprint pequeño
- **Después**: 0-1 intervenciones (solo cuando requiere Nivel 2/3 del usuario)
- **Tiempo de detección**: 1-5min (vs 6-15min con usuario preguntando)
- **Confianza del usuario**: alta si el sistema dice TODO VERDE y realmente lo es

## Archivos modificados

- `~/.hermes/skills/devops/agent-discipline/SKILL.md` — R10-calle elevado en sección "Reglas nuevas"
- `~/.hermes/skills/devops/enjambre-autogestion/SKILL.md` — referencia cruzada en "Pitfall: cron LLM puede mentir"
- `~/.hermes/scripts/check_kanban_real.py` — script de diagnóstico autoritativo (NUEVO, soporte)