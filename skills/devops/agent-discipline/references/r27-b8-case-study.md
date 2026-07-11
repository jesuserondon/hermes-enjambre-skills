# R27 Sequel — B8 (Build Desincronizado, Chunk Hash Mismatch)

**Sesión origen**: Ebook Sprint 3.3.1 v3, 2026-06-18 22:00-23:00 VE.
**Referencia complementaria**: `r27-server-stale-build-nextjs.md` (caso R27 original).
**Severidad**: BLOCKER — toda la app es inaccesible.

## TL;DR

R27 (kill + restart) es **incompleto** si no se recompila `.next/`. La secuela R27+B8 que el qa-visual descubrió demuestra que **el orden correcto es SIEMPRE**:

1. Kill servers viejos
2. `rm -rf .next` (root si hay ownership mixta, ver R28)
3. `npx next build` (como owner real del proyecto)
4. **Verificar integridad chunks↔HTML** antes de declarar listo
5. Relanzar servers

Si te saltas el paso 2-3 o el 4, el server arranca con un bundle mid-estado y el HTML referencia hashes de chunks que no existen en disco.

## Síntomas de B8

| | |
|---|---|
| HTTP | Las páginas devuelven 200 con HTML, pero con `<script src="/_next/static/chunks/...hash.js">` apuntando a archivos inexistentes |
| Browser | "Application error: a client-side exception has occurred" sobre fondo blanco |
| Console | 18× "400 Bad Request" (chunks faltantes) + 4× "Loading chunk N failed" |
| API endpoints | funcionan (curl retorna formato correcto) — el problema es SOLO el SSR |
| `Application error` en HTML | SÍ (es la firma canónica) |

## Reproducción (mínima)

```bash
# Asume: server corriendo con bundle X, haces fix de código, corres `next build`
# que regenera bundle Y. PERO matas el server DESPUÉS del build sin rearrancar.
# El server arranca: ¿cuál bundle carga?

# Caso verificado 2026-06-18:
# 21:40 — fix B1+B3 escribe src/ (nuevo bundle a compilar)
# 21:47 — code-builder del fix lanza :3096 → server carga bundle NUEVO (en RAM)
# 21:57 — `next build` recompila .next/ → bundle en disco es el NUEVO
# 22:05 — yo mato :3005 (PID viejo 3387340) → systemd Restart=always relanza
#         → server nuevo arranca PERO carga el bundle que ya tiene en memoria
#         → mismatch entre HTML servido y chunks en disco
```

**Antipatrón crítico**: cuando matas un `next-server` y systemd lo relanza automáticamente, el nuevo proceso lee `.next/BUILD_ID` del disco. Si hay mismatch entre el `BUILD_ID` actual del disco y el código que el server tenía en memoria, el HTML servido referencia chunks de otro build.

## Fix completo (R27 + R28 + B8)

### Paso 1: Identificar todos los next-server

```bash
ps -ef | grep -E 'next-server|next start' | grep -v grep | awk '{print $2, $3, $11, $12, $13, $14}'
```

### Paso 2: Matar todos (systemd unit `tms-ebooks.service` con Restart=always hará loop — ver R17)

**Preferencia R17**: si el server está bajo `systemd` con `Restart=always`, usar `sudo systemctl restart tms-ebooks` en lugar de `kill`. Razón: `kill` + Restart=always = loop infinito de respawns cada 5s.

Si NO hay systemd unit (caso típico de workers mentoria que lanzan `next start` directo):
```bash
for i in 1 2 3; do
  sudo -n kill -KILL $(ps -ef | grep -E 'next-server|next start' | grep -v grep | awk '{print $2}') 2>/dev/null
  sleep 2
  remaining=$(ps -ef | grep -E 'next-server|next start' | grep -v grep | wc -l)
  echo "intento $i: $remaining procesos"
  [ "$remaining" -eq 0 ] && break
done
```

### Paso 3: Limpiar permisos del proyecto (R28)

```bash
# Si hay ownership mixta (workers mentoria + jesuserondon), root chmod
sudo -n chmod -R u=rwX,g=rX,o=rX /home/jesuserondon/<proyecto>/src
sudo -n chmod -R u=rwX,g=rX,o=rX /home/jesuserondon/<proyecto>/test
```

### Paso 4: Root rm .next

```bash
sudo -n rm -rf /home/jesuserondon/<proyecto>/.next
ls /home/jesuserondon/<proyecto>/.next 2>&1  # debe decir "No such file"
```

### Paso 5: next build como owner real

```bash
sudo -n -u jesuserondon bash -lc 'cd /home/jesuserondon/<proyecto> && npx next build 2>&1 | tail -30'
```

**Verificar**: el output debe terminar con "Compiled successfully" o "✓ Compiled". Si termina con "Build error occurred" o errores TS, NO continuar — fix el error primero.

### Paso 6: Verificar integridad chunks↔HTML (CRÍTICO)

```bash
# Login + GET página (ajusta credenciales y URL)
curl -s -c /tmp/cookies -X POST http://192.168.1.108:3005/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"<test_master>","password":"<password>"}'

curl -s -b /tmp/cookies -L http://192.168.1.108:3005/<ruta> -o /tmp/page.html

# Verificar que TODOS los chunks referenciados existen en disco
missing=0
total=0
for chunk in $(grep -oE '/_next/static/chunks/[^"]+\.js' /tmp/page.html | sort -u); do
  total=$((total+1))
  disk="/home/jesuserondon/<proyecto>${chunk//\/_next\//\/.next/}"
  if [ ! -f "$disk" ]; then
    echo "MISSING $chunk → $disk"
    missing=$((missing+1))
  fi
done
echo "Chunks: $((total-missing))/$total existen en disco"
[ $missing -gt 0 ] && echo "B8 DETECTADO: bundle desincronizado. NO continuar." && exit 1
```

### Paso 7: Lanzar servers

```bash
# Producción (como owner real)
sudo -n -u jesuserondon bash -lc 'cd /home/jesuserondon/<proyecto> && source .env && \
  nohup ./node_modules/.bin/next start -p 3005 > /tmp/srv3005.log 2>&1 &'

# Testing (como mentoria con ALLOW_SKIP_2FA para qa-visual)
cd /home/jesuserondon/<proyecto>
ALLOW_SKIP_2FA=true nohup ./node_modules/.bin/next start -p 3096 > /tmp/srv3096.log 2>&1 &
```

### Paso 8: Health check final

```bash
sleep 5
for port in 3005 3096; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://192.168.1.108:$port/login)
  echo ":$port/login → HTTP $code"
done
```

## Por qué el qa-visual descubrió B8 y yo no

Cuando reinicié el server, **verifiqué el endpoint API** (`/api/admin/sessions` con curl) y retornaba el formato nuevo correcto. **Di por hecho que el frontend también funcionaba**. Pero el SSR usa chunks JavaScript separados que se cargan en el cliente — el API puede funcionar perfectamente y el frontend estar roto.

**Lección operativa**:
- **API OK ≠ frontend OK**. Next.js tiene 2 capas: server-side rendering (HTML + chunks) y API routes. Validar una no garantiza la otra.
- **El qa-visual con Playwright es el único gate que valida la capa cliente**. Confiar en "curl al API" como verificación final es R-15 violation.
- **Plantilla de verificación obligatoria pre-cierre** (revisar después de fix B8):

```markdown
## Criterio de GO (verificación obligatoria)

- [ ] `curl /api/<endpoint>` retorna formato esperado
- [ ] `curl /<página> -L` retorna HTML sin "Application error"
- [ ] TODOS los `/_next/static/chunks/*.js` referenciados existen en disco (verificar con grep)
- [ ] Playwright abre `<página>` en 3 viewports sin console errors críticos
```

## Caso real completo (Sprint 3.3.1 v3, 2026-06-18 22:00-23:00 VE)

| Tiempo | Acción | Estado |
|---|---|---|
| 20:29 | Code-builder lanza :3005 (PID 3387340) con bundle X | OK |
| 21:40 | Code-builder aplica fix B1+B3 a `src/app/api/admin/sessions/route.ts` | código nuevo en disco |
| 21:47 | Code-builder lanza :3096 (PID 3470258) con `ALLOW_SKIP_2FA=true` para testear | server :3096 con bundle X (mismo que :3005) |
| 21:57 | `next build` recompila `.next/` con bundle Y (nuevo) | disco tiene bundle Y |
| 22:05 | Yo mato :3005 (PID 3387340) sin recompilar | systemd Restart=always relanza con PID 3489756 PERO leyendo `.next/` mid-estado |
| 22:09 | curl a `/api/admin/sessions` retorna formato NUEVO | API OK (pero NO garantiza frontend OK) |
| 22:10 | qa-visual `t_980c492c` descubre B8: HTML con chunks viejos que NO existen | **NO-GO** |
| 22:30 | R28 ejecutado: kill + rm .next + next build + restart | bundle limpio |
| 01:25 | T4''' qa-visual `t_77e92369`: desktop GO, mobile/tablet NO-GO (B9-B14 regresiones) | **cierre parcial** |

**Diferencia entre mi verificación (API OK) y la del qa-visual (frontend OK)**: 1 capa de validación. Esa 1 capa es la que R27+R28+R-B8 captura como regla.

## Para futuros sprints con Next.js

1. **Plantilla obligatoria** en body de cualquier card code-builder que toque código SSR:
   ```markdown
   ## Criterios de GO
   - [ ] `curl http://<real>:<port>/<ruta>` retorna HTML sin "Application error"
   - [ ] TODOS los chunks JS referenciados en el HTML existen en disco
   - [ ] Playwright abre la página en 3 viewports sin console errors críticos
   ```

2. **Si el user pide "máxima calidad"** (como en esta sesión): ejecutar TODO el flujo R27+R28 hasta tener screenshots OK antes de pedir OK final. El usuario NO acepta "API OK, asumo frontend OK".

3. **Watchdog opcional** (futuro): cron que cada 5 min verifique `curl /api/admin/stats | jq` + `curl /admin | grep -c "Application error"` y alarme si detecta B8. Por ahora, el qa-visual es el detector humano más confiable.