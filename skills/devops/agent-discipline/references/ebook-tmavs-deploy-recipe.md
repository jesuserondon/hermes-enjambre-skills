# ebook.tmavs.com — Receta de deploy y reinicio (2026-06-18)

## Topología REAL (verificada)

| Componente | Qué es | Dónde |
|---|---|---|
| `ebook.tmavs.com` (URL pública) | Dashboard ESTÁTICO homepage | Container Docker `ghcr.io/gethomepage/homepage:latest` (ID `0b5ac1c05b68`), mount `/home/jesuserondon/dashboard/config` |
| App del ebook (Next.js 15.5) | API + páginas dinámicas | `tms-ebooks.service` (SystemD, user=jesuserondon, `npm run start` → `next start -p 3005`) |
| Port 3005 | Sirve la app del ebook | SystemD lo levanta, **NO es el que sirve ebook.tmavs.com** directamente |
| Caddy (reverse proxy) | Mapea subdominios → containers/services | Container `tms-caddy` (ID `074ce04715ba`) |

**Consecuencia crítica**: el endpoint `/api/stats/summary` que escribimos en F2.3 vive en la app del ebook (:3005), NO en `ebook.tmavs.com`. Para que `ebook.tmavs.com` muestre el dashboard dinámico con datos reales, hay que:

1. Configurar Caddy para que `ebook.tmavs.com` (o un subdominio) → reverse proxy → `localhost:3005` (app del ebook)
2. Reiniciar Caddy: `sudo docker restart tms-caddy`
3. Verificar en browser: `curl -L https://ebook.tmavs.com` debe devolver HTML de la app, no de homepage estática

## NO HACER (antipatrones verificados)

- ❌ `kill -9 <pid>` sobre el next-server root — SystemD `Restart=always + RestartSec=5` lo rearranca en 5s, loop infinito
- ❌ Asumir que `ebook.tmavs.com` = la app del ebook — es homepage estática
- ❌ Declarar F2 lista sin verificar la UI pública visible al usuario (R18 agent-discipline)
- ❌ Decir "ya está en producción" solo porque el endpoint responde curl

## Procedimiento correcto para reiniciar la app del ebook

```bash
# 1. Verificar qué tiene el puerto 3005
ss -ltnp | grep :3005
# Si es containerd-shim (root), es otro container. Identificar:
sudo docker ps --format 'table {{.ID}}\t{{.Image}}\t{{.Names}}\t{{.Ports}}' | grep -E '3005|ebook'

# 2. Build (si hay código nuevo en src/)
cd /home/jesuserondon/automatizacion-ebooks
sudo -n -u jesuserondon npx next build  # exit 0 si OK

# 3. Restart via SystemD (NO kill manual)
sudo systemctl restart tms-ebooks
sleep 5
systemctl status tms-ebooks --no-pager  # debe decir active (running)

# 4. Verificar
curl -s -o /dev/null -w 'HTTP:%{http_code}\n' http://localhost:3005/login
curl -s -c /tmp/jar.txt -H 'Content-Type: application/json' \
  -d '{"email":"test-master-int@tms-test.com","password":"MasterPass123!"}' \
  http://localhost:3005/api/auth/login
curl -s -b /tmp/jar.txt -X POST -H 'Content-Type: application/json' -d '{}' \
  http://localhost:3005/api/auth/skip-2fa
curl -s -b /tmp/jar.txt http://localhost:3005/api/stats/summary
```

## Procedimiento para que ebook.tmavs.com muestre la app (Nivel 2/3)

Requiere reconfigurar Caddy. Requiere OK explícito del usuario.

1. Backup del Caddyfile actual:
   `sudo docker exec tms-caddy cat /etc/caddy/Caddyfile > ~/backups/caddyfile-$(date +%Y%m%d-%H%M%S).bak`

2. Editar `/etc/caddy/Caddyfile` (o donde esté montado en el container) para añadir:
   ```
   ebook.tmavs.com {
       reverse_proxy localhost:3005
   }
   ```

3. Validar config: `sudo docker exec tms-caddy caddy validate --config /etc/caddy/Caddyfile`

4. Reload (sin downtime): `sudo docker exec tms-caddy caddy reload --config /etc/caddy/Caddyfile`

5. Verificar: `curl -L https://ebook.tmavs.com` debe devolver HTML con `<title>Tu Mente Sabia - Automatización de Ebooks</title>` (de page.tsx, no de homepage estática)

## Estado actual (2026-06-18 12:18 VE)

- ✅ F2.3 T1 code-builder: `/api/stats/summary` creado y compilado en `.next/server/app/api/stats/summary/route.js`
- ✅ `next build` exit 0, BUILD_ID = `EllOn-HdA37jIZCg8mYMh`
- ✅ `tms-ebooks.service` activo, :3005 responde HTTP 200
- ❌ `/api/stats/summary` retorna HTTP 404 (next-server root está sirviendo `.next/` viejo o ruta no registrada)
- ❌ `ebook.tmavs.com` sigue siendo homepage estática
- 📦 Backup pre-deploy: `~/backups/ebook-pre-fase23-20260618-114738/`

## Lección operativa (R17 agent-discipline)

Cuando un proceso está bajo SystemD `Restart=always`, **siempre** usa `systemctl restart <service>` para reiniciarlo, NUNCA `kill`. El `kill` genera loop infinito porque SystemD lo rearranca en `RestartSec` segundos, y si matas otra vez, vuelve a aparecer. El método correcto es atómico: `systemctl restart` mata el proceso padre Y todos sus hijos en una operación, luego los levanta limpios.
