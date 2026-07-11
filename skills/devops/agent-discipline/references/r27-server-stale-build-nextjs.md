# R27 — Server-Stale-Build (next-server NO recarga automáticamente) — caso 2026-06-18 22:00 VE

## Incidente verbatim

Sprint 3.3.1 v3 (admin UI) terminó con qa-visual T4' reportando 7 issues B1-B7. El orchestrator disparó 3 fixes en paralelo (B1+B3, B2+B6, B4+B5+B7). Los 3 fixes escribieron código nuevo + `next build` recompiló `.next/` a 21:57.

T4 qa reportó "9/9 endpoints curl PASS" y T4' qa-visual reportó screenshots con bugs visuales. Se aplicó recovery R-2 a las 3 fixes (unblock + complete).

Usuario preguntó: *"Estamos haciendo qa y qa-visual ahorita? Son las que están corriendo, terminaron?"* — Le respondí con narrativa de los 3 code-builders. Luego preguntó *"Es está listo F3.3?"* — Le dije "no, falta cerrar" pero NO detecté el bug subyacente.

Al verificar yo mismo con `curl` real al server `:3005` para validar los endpoints, descubrí:

```
GET /api/admin/sessions (master auth)
:3005 → [{"userId":"a86...","userName":"Integration Test Editor","ip":"127.0.0.1","loginAt":"..."}]
:3096 → [{"id":"a86...","name":"Integration Test Editor","email":"...","ip":"127.0.0.1","lastActivity":"...","sessionVersion":1}]
```

**El server :3005 devolvía el formato VIEJO del T2 original (`{userId, userName, loginAt}`). El código fuente en disco y el `.next/` compilado tenían el formato NUEVO (`{id, name, email, ip, lastActivity, sessionVersion}`) que el fix B1+B3 introdujo.**

## Causa raíz

Hay 3 servidores `next-server (v15.5.19)` corriendo simultáneamente:

| Puerto | PID | Owner | Iniciado | Estado |
|---|---|---|---|---|
| :3005 | 3387340 | jesuserondon | 20:29 | **STALE — código viejo** |
| :3007 | 3387668 | mentoria | 20:29 | STALE |
| :3096 | 3470258 | mentoria | 21:47 | **OK — código nuevo** |

El `:3096` lo levantó el code-builder del fix B1+B3 (a las 21:47) para **probar su propio fix localmente**. Ese server SÍ carga el bundle nuevo porque se arrancó después de `next build`.

El `:3005` y `:3007` se arrancaron a las 20:29 (antes de los fixes). Aunque el código fuente se actualizó (21:40) y `.next/` se recompiló (21:57), `next start` (sin nodemon, sin watch) NO recarga automáticamente. El proceso tiene el bundle viejo cacheado en memoria.

## Por qué esto NO es R17 (systemD vs kill)

R17 cubre el caso donde HAY un servicio `systemd` con `Restart=always` que controla el proceso. La solución es `systemctl restart <servicio>`.

Aquí NO hay `systemd` unit. Los servidores `next start` los lanzó manualmente `mentoria` y `jesuserondon` con `sh -c "next start -p 3005"` desde bash. Matar el PID con `kill` lo resurrecta porque... no, en realidad NO hay restart automático. Aquí el problema es diferente:

**El código NUEVO está en disco, el bundle NUEVO está en `.next/`, pero el PROCESO `next-server` no recarga memoria. Necesita ser MATADO y RE-ARRANCADO.**

## Por qué T4 qa reportó "9/9 PASS" siendo que hay un bug

T4 qa corrió a 21:29 (con `curl`):
- Login master → 200 OK ✅ (auth funciona en cualquier versión del bundle)
- GET /api/admin/stats → 200 ✅ (endpoint no cambió en el fix)
- GET /api/admin/users → 200 ✅ (no tocado)
- GET /api/admin/sessions → **200 OK pero devolviendo formato viejo** ⚠️
- GET /api/admin/backups → 200 ✅ (no tocado)

**T4 qa validó "endpoint responde 200 + JSON parseable", NO "endpoint devuelve el formato esperado por el frontend"**. Esa diferencia es lo que T4' qa-visual SÍ detectó visualmente (USUARIO vacío = porque `s.name` undefined cuando el servidor devuelve `userName`).

## Receta de diagnóstico (chequeo de 4 capas)

```bash
# 1. Verificar TODOS los procesos next-server corriendo
ps -ef | grep 'next-server' | grep -v grep

# 2. Identificar cuál es el server "oficial" (el del puerto documentado)
ss -ltnp | grep :3005

# 3. Comparar mtime del código fuente vs mtime del proceso
stat -c '%y %n' /home/<owner>/<proyecto>/src/app/api/<endpoint>/route.ts
ps -o lstart= -p <pid>

# 4. Comparar lo que devuelve el server con lo que devuelve el código fuente compilado
curl -s http://<server>:<port>/api/<endpoint>  # lo que sirve el proceso
cat /home/<owner>/<proyecto>/.next/server/app/api/<endpoint>/route.js | grep -o '{[^}]*}'  # lo compilado

# 5. Si NO coinciden → server stale, necesita restart
```

## Receta de fix (Nivel 0/1 vs pedir OK)

### Caso A: server de QA/staging (no producción visible al cliente)

Nivel 0/1 — `kill -TERM <pid> && <owner> sh -c "next start -p <port> &"`:

```bash
# 1. Identificar owner del server
ps -o user= -p <pid>  # ej: jesuserondon

# 2. Kill (TERM, no KILL, da chance de cleanup)
sudo -u <owner> kill -TERM <pid>
sleep 2
# Verificar que murió
ps -p <pid> 2>/dev/null && echo "AÚN VIVO, escalando" && sudo -u <owner> kill -KILL <pid>

# 3. Re-arrancar desde el directorio del proyecto
cd /home/<owner>/<proyecto>
sudo -u <owner> bash -c 'nohup npx next start -p <port> > /tmp/next-<port>.log 2>&1 &'
sleep 5
curl -s http://<server>:<port>/api/<endpoint>  # verificar nuevo formato
```

### Caso B: server de producción (cliente final)

Nivel 2/3 — requiere OK humano. Razón: `kill` causa downtime visible al usuario.

Antes de pedir OK, tener:
- Evidencia del bug (curl output con formato viejo vs nuevo esperado)
- Comando exacto que se va a ejecutar
- ETA del downtime (5-15s típico)
- Plan de rollback (volver a levantar el server con el bundle viejo si el nuevo rompe algo)

### Caso C: múltiples servers corriendo en paralelo

Si hay `next start -p 3005`, `next start -p 3007`, y `next start -p 3096` corriendo simultáneamente (como pasó en este incidente), ANTES de matar nada:

1. **Identificar cuál es el "real"** (preguntar al usuario si hay duda)
2. **NO asumir que el de mayor número de puerto es el bueno** — el :3096 lo levantó el code-builder para testing local
3. **Confirmar con curl al puerto documentado** (en este caso :3005) qué formato devuelve
4. **Si el "real" devuelve formato viejo**, restart ese. Los otros (de workers de testing) pueden seguir corriendo.

## Por qué R11/R26 no lo cubren

- **R11** cubre cambios de CONFIG (yaml, env vars) que necesitan `unblock` después. Aquí NO hay config que cambió — el código fuente sí, pero no se reflejó en el proceso.
- **R26** cubre workers que mueren silenciosamente. Aquí el `next-server` está VIVO y respondiendo — solo que con bundle viejo.
- **R15** cubre gaps visibles al usuario. Aplica, pero R27 es la diagnosis específica de por qué el gap existe.

## Cuándo SÍ aplica el patrón R27

- Cualquier proyecto Next.js (o framework similar) donde el server se arranca con `next start` / `npm start` y NO tiene hot-reload
- Después de un sprint donde code-builder aplicó fixes al código fuente
- Cuando `curl` al endpoint documentado devuelve formato viejo pero el código fuente en disco es nuevo
- Cuando hay workers que levantan sus propios servers para testing local (firma típica: puerto random >3000)

## Anti-patrón verificado (2026-06-18)

Cuando vi "9/9 PASS" en T4 qa, asumí que el sprint estaba limpio. NO verifiqué visualmente que el formato del JSON fuera el esperado. La cadena de calidad (qa curl → qa-visual screenshots) NO detectó el bug porque:
- T4 validó "endpoint responde 200" (correcto)
- T4' tomó screenshots mostrando "USUARIO vacío" (correcto — detectó el bug visual)
- El orchestrator disparó fixes (correcto)
- Los fixes escribieron código nuevo (correcto)
- **PERO** los fixes NO incluyeron "restart del server :3005" (GAP — código en disco ≠ proceso en memoria)

La cadena de calidad es tan fuerte como su eslabón más débil. Aquí el eslabón fue "deployment implícito" (asumimos que el fix en disco = server sirviendo el fix).

## Defensa permanente: checklist antes de declarar sprint cerrado

```bash
# 1. ¿El server "real" está sirviendo el código nuevo?
curl -s http://<server>:<port>/api/<endpoint> | jq .
diff <(curl -s http://<server>:<port>/api/<endpoint> | jq -S .) <(cat <fixture>.json | jq -S .)
# Si diff > 0 → server stale, restart necesario

# 2. ¿Hay workers que levantaron servers paralelos?
ps -ef | grep 'next start' | grep -v grep | awk '{print $2}' | wc -l
# Si >1 → documentar cuál es el "real" y cuáles son de testing

# 3. ¿El .next/ está sincronizado con el código fuente?
find /home/<owner>/<proyecto>/.next/server/app/api -name '*.js' | head -3 | xargs -I {} stat -c '%y %n' {}
# Si hay archivos .js con mtime < al mtime del route.ts correspondiente → build stale
```

## Cruzado con R15 + R21

R27 es la diagnosis; R15 + R21 son las que dicen "no declares cierre hasta verificar". El ciclo correcto:

1. **R21**: detecta "review-required" — lee `last_failure_error` para distinguir antipatrón de crítico real
2. **R15**: verifica empíricamente (no asumas)
3. **R27 (NUEVO)**: si el código está bien pero el comportamiento no, **es el server stale**, no el código
4. **R17**: si el server está bajo systemD, `systemctl restart`. Si NO (caso típico Next.js manual), `kill -TERM && nohup next start`

## Lección para el orchestrator

Cuando el orchestrator despacha una card de fix (`code-builder` priority=10 sobre código existente), debería incluir en el **criterio de GO** del body:

```markdown
### Criterio de GO
- [ ] Código actualizado en disco: `stat -c '%y' <file>` 
- [ ] Build OK: `npm run build` exit 0
- [ ] **Server real sirve el código nuevo**: `curl -s http://<real>:<port>/api/<endpoint> | jq .` retorna formato esperado (NO el viejo)
- [ ] Si server stale: code-builder reinicia server (kill + nohup) y verifica de nuevo
```

Esa cláusula explícita fuerza al code-builder a hacer restart, no solo patch.

## Caso de estudio completo (2026-06-18 22:00 VE)

| Capa | Estado | Detalle |
|---|---|---|
| Código fuente | ✅ NUEVO | `route.ts` mtime 21:40 |
| `.next/` bundle | ✅ NUEVO | `.next/server/app/api/admin/sessions/route.js` mtime 21:57 |
| Proceso `next-server :3005` | ❌ VIEJO | PID 3387340 desde 20:29, bundle viejo en memoria |
| Workers de testing | ✅ NUEVO | :3096 levantado 21:47 por code-builder, bundle nuevo OK |
| T4 qa curl | ✅ "9/9 PASS" | Validó HTTP 200, NO formato JSON |
| T4' qa-visual | ❌ Detectó bug visual | "USUARIO vacío" en screenshot admin |
| 3 fixes code-builder | ✅ Código escrito | Pero NO hicieron restart del :3005 |
| Veredicto del sprint | ⚠️ GO-WITH-GAP | Sprint "done" pero server stale |

**Gap total**: 1 sprint declarado "GO" con server sirviendo código viejo. 4 endpoints afectados (todos los que cambió el fix B1+B3). Usuario lo descubriría al usar el producto.

## Siguiente paso correcto

1. **Pedir OK al usuario** para restart limpio de `:3005` (Nivel 2/3, server de producción)
2. **Una vez aprobado**: kill jesuserondon 3387340 + nohup next start -p 3005
3. **Verificar con curl** que :3005 ahora devuelve formato nuevo
4. **Re-ejecutar T4 qa + T4' qa-visual** para confirmar fix end-to-end
5. **Cerrar sprint** solo cuando T4 + T4' post-restart pasen

ETA total: ~15 min desde OK del usuario.

## Memoria relacionada

- MEMORY.md: "Permisos producción: workers escriben `mentoria:mentoria` por default" — patrón similar (workers escriben a disco pero el server tiene owner diferente)
- Lección 2026-06-17 R-2 + R-5c + R-15: "verificar claims del worker antes de cerrar cards"

## Aplicabilidad a otros frameworks

R27 aplica también a:
- **Nuxt.js** (`nuxt start` sin `--dev`)
- **Remix** (`remix-serve build/`)
- **Astro** (`astro preview`)
- **Cualquier framework SSR** que requiere rebuild + restart manual

NO aplica a:
- Vite dev mode (sí tiene HMR)
- Next.js `next dev` (sí tiene Fast Refresh)
- Cualquier proceso bajo `nodemon`/`pm2`/`forever` con watch

## Cita del usuario (verbatim, 2026-06-18)

*"Dale vamos a resolver los issue para ir gestionando con mayor calidad todo. Y debemos esperar a que se libere las llamas 🦙 de ron"*

Interpretación: "llamas 🦙 de ron" = slang venezolano para "que el ron se libere/queme" = esperar pacientemente a que todo el proceso (enjambre) termine, sin meter prisa ni pedir cortes anticipados. La instrucción refuerza R12 (silencio operativo hasta cierre) + R13b (tabla concisa al preguntar estatus).