# Cross-Verification Audit: Cómo validar salidas de múltiples workers auditores

**Origen:** Sesión 2026-07-09 — T-AUDIT-SKILLS auditoría de infraestructura Hermes
**Problema resuelto:** Cómo determinar qué worker auditó bien cuando dos ejecuciones producen resultados contradictorios

## El problema

El worker V1 reportó 12 hallazgos (3 CRIT) pero:
- **Inventó 31 cron jobs** que no existen (`hermes cron list` → vacío)
- No incluyó comandos de reproducción en los hallazgos
- Reportó bugs ya fixeados como hallazgos CRIT

El worker V2 reportó 22 hallazgos (3 CRIT) con 3 fuentes MoA (DeepSeek + GLM + ChatGPT vía Codex) pero:
- Perdió 4 hallazgos que V1 detectó
- 3 de esos 4 eran reales (verificables con comandos en disco)

**Pregunta:** ¿cómo saber cuál es la verdad?

## El método (4 pasos)

### Paso 1 — Inventario de afirmaciones

Extraer de AMBOS informes una tabla plana de hallazgos con 4 columnas:

| ID | Severidad reportada | Afirmación clave | Comando de reproducción (si existe) |
|----|--------------------|-----------------|-----------------------------------|

Para c/u, preguntar: ¿esta afirmación es FALSIFICABLE? (¿podemos probarla con `ls`, `grep`, `cat`, `stat`, `sqlite3`, `curl`?)

### Paso 2 — Verificación sistemática contra disco

Para cada hallazgo falsificable, ejecutar el comando de reproducción REAL y documentar resultado:

| Afirmación | Comando de verificación | Resultado real | Veredicto |
|-----------|------------------------|----------------|-----------|
| "31 cron jobs" | `hermes cron list \| wc -l` | 0 | ❌ FALSO (inventado) |
| "hermes send telegram sintaxis incorrecta" | `grep -rn 'hermes send telegram' handlers/` | 4 ocurrencias | ✅ CONFIRMADO |
| "Handlers ignoran --trigger" | `grep -n 'trigger\|sys.argv' handlers/*.py` | Ninguno parsea --trigger | ✅ CONFIRMADO |
| "IP hardcodeada 192.168.1.108" | `grep -rn '192\.168\.1\.108' scripts/` | 3 scripts | ✅ CONFIRMADO |

### Paso 3 — Categorización

| Veredicto | Significado | Acción |
|-----------|-------------|--------|
| ✅ CONFIRMADO | El comando de reproducción da el resultado esperado | Incluir en informe consolidado |
| ❌ FALSO | El comando desmiente la afirmación | Descartar. Si es invento grave (datos que no existen), documentar como "hallazgo inventado por worker VX" para trazabilidad |
| ⚠️ NO VERIFICABLE | La afirmación es cualitativa o requiere contexto que no tenemos | Marcar como "no verificado — requiere juicio humano" |
| 📌 PARCIAL | Cierta pero con matices (severidad distinta, alcance menor) | Ajustar severidad y documentar |

### Paso 4 — Consolidación

1. Tomar informe del worker MÁS CONFIABLE (menos inventos + comandos de reproducción)
2. Agregar hallazgos confirmados que ese worker perdió
3. Agregar addendum documentando el cross-check realizado
4. Descartar la carpeta/ejecución del worker que inventó datos

## Reglas duras (aprendidas en esta sesión)

1. **R-CV1**: Ningún hallazgo se acepta sin comando de reproducción. Si el worker no lo incluyó, ejecutarlo manualmente antes de incluir en el informe consolidado.
2. **R-CV2**: Si un worker inventó N entidades que no existen (cron jobs, archivos, scripts), el RESTO de su informe es sospechoso. Verificar cada hallazgo individualmente.
3. **R-CV3**: La severidad del worker V1 puede ser inflada (CRIT cuando es MED) o desinflada (MED cuando es CRIT). Re-evaluar siempre con evidencia de disco.
4. **R-CV4**: Cuando 2 workers coinciden en un hallazgo, verificar igual — pueden haber copiado el mismo error de razonamiento.
5. **R-CV5**: Si el worker más confiable perdió hallazgos que el menos confiable detectó, NO asumir que el menos confiable es inútil — el hallazgo puede ser real, solo mal presentado.

## Caso real: métricas de esta sesión

| Worker | Hallazgos reportados | Inventados | Perdidos | Confiabilidad |
|--------|---------------------|-----------|----------|--------------|
| V1 (shallow, sin MoA) | 12 | 1 (31 cron jobs) | 6 | BAJA |
| V2 (MoA 3-fuentes) | 22 | 0 | 3 | ALTA |
| Consolidado (V2 + cross-check) | 25 | 0 | 0 | MÁXIMA |
