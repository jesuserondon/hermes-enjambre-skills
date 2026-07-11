# Rúbrica de Evaluación de Informes de Investigación — 6 Dimensiones

**Creada:** 2026-07-10  
**Origen:** Solicitud de Jesús durante diseño post-Sprint 3  
**Propósito:** Evaluar documentos de investigación (dossiers de marca, análisis de mercado, informes estratégicos) contra 6 dimensiones objetivas. Cada dimensión se puntúa 1-5.

## Las 6 Dimensiones

| # | Dimensión | Icono | Qué mide | 1 (Mínimo) | 3 (Aceptable) | 5 (Excelente) |
|---|-----------|-------|----------|------------|----------------|----------------|
| 1 | **Fuentes** | 🎯 | Calidad, cantidad y diversidad de fuentes citadas | Solo blogs + Wikipedia, una fuente repetida N veces | Mix de fuentes primarias y secundarias, 2-3 idiomas | Fuentes oficiales, reportes de marca, datos gobierno, múltiples idiomas, URLs verificables |
| 2 | **Estructura** | 📋 | Organización y coherencia del documento | Muro de texto sin jerarquía, divaga, no concluye | Tiene secciones lógicas, resumen ejecutivo, conclusión | Resumen ejecutivo, tabla de contenidos, secciones anidadas, conclusiones accionables, apéndices |
| 3 | **Profundidad** | 🔍 | Nivel de detalle y especificidad | Genérico ("importante marca china"), opiniones sin datos | Datos duros (cifras, fechas, modelos), algo de contexto histórico | Datos específicos, contexto histórico completo, comparativas con competidores, análisis de tendencias, proyecciones |
| 4 | **Actualidad** | ⏱️ | Qué tan reciente es la información | Datos de 3+ años atrás sin disclaimer | Datos del último año (2025-2026) | Datos del último semestre, menciones a eventos recientes, proyecciones actualizadas con fuentes |
| 5 | **Objetividad** | ⚖️ | Balance y ausencia de sesgo | Solo halagos, lenguaje promocional, parece comunicado de prensa | Presenta métricas positivas y negativas, menciona competidores | Reconoce limitaciones del análisis, incluye riesgos, críticas, y datos negativos. Equilibrio claro. |
| 6 | **Utilidad** | 💡 | Qué tan accionable es para el lector | Termina sin conclusión, datos sueltos sin análisis | Recomendaciones concretas, identifica oportunidades/riesgos | Recomendaciones priorizadas, líneas de acción específicas, identifica gaps de información, sugiere próximos pasos |

## Cómo aplicar

### Scoring
- Cada dimensión: 1 a 5
- Score compuesto: suma total / 30 * 100 = %
- Interpretación:
  - 90-100% → Excelente, listo para presentar
  - 70-89% → Bueno, mejoras menores recomendadas
  - 50-69% → Aceptable, necesita revisiones significativas
  - <50% → Insuficiente, requiere re-trabajo

### Formato de reporte

```markdown
## Evaluación: [Nombre del Informe]

| Dimensión | Puntaje | Evidencia |
|-----------|---------|-----------|
| 🎯 Fuentes | 4/5 | Cita datos de ventas 2024, presencia en 65 países. Le falta citar fuentes financieras o casa matriz. |
| 📋 Estructura | 5/5 | Resumen ejecutivo, evolución por etapas, datos de ventas. Bien organizado. |
| 🔍 Profundidad | 4/5 | Cubre historia, productos, ventas. Podría profundizar en precio y competidores. |
| ⏱️ Actualidad | 5/5 | Datos 2024, vigente. |
| ⚖️ Objetividad | 3/5 | Inclinación positiva — casi no menciona riesgos ni debilidades. |
| 💡 Utilidad | 4/5 | Útil para entender el mercado. Falta "implicaciones para Venezuela". |

**Score compuesto: 25/30 (83%) — Bueno, con oportunidad en objetividad.**
```

### Uso en el enjambre

Para evaluación automatizada, el script `moj_eval_prompt.md` (en `benchmarkin MOA/`) puede extenderse para incluir estas 6 dimensiones como criterios de evaluación estructurados.
