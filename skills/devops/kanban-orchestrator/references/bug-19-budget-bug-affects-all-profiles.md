# Bug 19 — Budget bug en un profile afecta a N profiles, no solo al que falla (2026-06-18)

**Síntoma**: un worker del enjambre se queda sin iteraciones (`timed_out: iteration budget exhausted (50/50)`). Parchás su profile yaml de `max_turns: 50` a `max_turns: 80`. Crees que está resuelto. Pero los OTROS 11 profiles del enjambre tienen el MISMO bug y van a fallar cuando les toque correr.

**Caso real (2026-06-18)**: descubrí bug en `qa.yaml`. Parché `qa.yaml`, `code-reviewer.yaml`, `code-builder.yaml` (los 3 en uso ese sprint). Pero `qa-visual.yaml` también tenía `max_turns: 50` y nadie se dio cuenta hasta la siguiente sesión, cuando qa-visual se quedó sin budget. Re-trabajo innecesario.

## Receta obligatoria (budget bug en un profile)

Cuando un profile del enjambre tiene un bug de config que afecta `max_turns` / `max_iterations` / `max_runtime_seconds` / cualquier setting que el dispatcher lee al `claim`:

1. **ANTES de parchar el que falló**, listar todos los profiles del enjambre:
   ```bash
   ls <project>/configs/profiles/*.yaml
   ```

2. **Grep el setting afectado en TODOS** los yaml:
   ```bash
   grep -nE 'max_turns|max_iterations' <project>/configs/profiles/*.yaml
   ```

3. **Parchear TODOS los que tengan el valor malo**, no solo el que disparó el bug.

4. **Si el proyecto tiene 10+ profiles**, usar sed en loop o un script Python que parchee todos:
   ```bash
   for f in <project>/configs/profiles/*.yaml; do
     sed -i 's/max_turns: 50/max_turns: 80/' "$f"
   done
   ```

5. **Verificar con grep recíproco**:
   ```bash
   # debe retornar N (todos los profiles actualizados)
   grep -l "max_turns: 80" <project>/configs/profiles/*.yaml | wc -l
   # debe retornar 0 (ningún profile quedó con el valor malo)
   grep -l "max_turns: 50" <project>/configs/profiles/*.yaml | wc -l
   ```

## Convención recomendada

Cuando se crea el enjambre de un proyecto, definir un `default_budget: {max_turns: 80}` y aplicarlo a TODOS los profiles desde el inicio. Si después hay que subir, es UN solo cambio, no N.

## Conexión con R11 de agent-discipline

Cambiar config que afecta cards bloqueadas → `unblock` en el mismo turno. Si el cambio es un budget bug que afecta N profiles, el `unblock` se aplica a las cards bloqueadas por ESA categoría de bug, no solo a la que disparó el síntoma.

## Señales de que esto está pasando

- Worker dio `timed_out: iteration budget exhausted (X/X)` con X pequeño (50 o menos).
- Buscás en su yaml, encontrás `max_turns: <X>` o similar.
- **Pregunta obligatoria antes de fixear**: ¿cuántos otros yaml del mismo proyecto tienen el mismo campo con el mismo valor?
- Si la respuesta es ">1", es bug sistémico. Auditar todos.

## Anti-temptation

"No, pero ese profile no se usa en este sprint, no vale la pena". **Vale la pena**. El próximo sprint lo va a usar y va a fallar. O peor, lo va a usar un Kaizen card sin que vos te des cuenta y queda como "bug raro" sin diagnosticar.
