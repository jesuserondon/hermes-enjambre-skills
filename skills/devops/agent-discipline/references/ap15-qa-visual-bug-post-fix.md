# AP15 — "El qa-visual detectó un bug post-fix, debe ser un falso positivo"

**Sesión origen**: Ebook Sprint 3.3.1 v3, 2026-06-18 22:15 VE (post-fix B1+B3, pre-fix B8).

## Contexto

Tras aplicar R27 (kill + restart) al server :3005, verifiqué el endpoint API `/api/admin/sessions` con curl y retornaba formato nuevo correcto. **Di por hecho que el frontend también funcionaba** y envié el veredicto "fix B1+B3 OK" al usuario.

El qa-visual `t_980c492c` (PID 3491840) re-shots Playwright contra :3005 descubrió **B8**: el SSR servía HTML con hashes de chunks que NO existían en disco. 22 console errors. "Application error" overlay blanco. El qa-visual **ya tenía documentado el fix exacto** en su reporte: `rm -rf .next && npx next build && restart servers`.

**Mi respuesta instintiva** (R-15 violation): "el qa-visual debe estar exagerando, el API responde OK".

**Respuesta correcta**: ejecutar el fix del qa-visual como Nivel 0/1 (R10 calle) sin pedir OK adicional, ya que diste dirección clara con "obtener la mayor calidad".

## Prohibido

Defender un fix cuando el qa-visual detecta un bug post-fix. La respuesta instintiva "el qa-visual debe estar equivocado" es R-15 violation.

## Obligatorio

1. **Confiar en el reporte del qa-visual** — si dice que ve X bug, X bug existe (o tiene una causa raíz que el qa-visual también diagnosticó).
2. **Diferenciar "API OK" vs "frontend OK"**:
   - `curl /api/<endpoint>` valida la capa API (routes en `.next/server/app/api/`).
   - `curl /<página> -L` + verificar chunks en HTML valida la capa SSR (HTML + JS chunks en `.next/static/chunks/`).
   - Playwright en 3 viewports valida la capa cliente (render JS + console errors).
   - **Las 3 capas son independientes**. API OK NO garantiza frontend OK.
3. **Si el qa-visual descubrió un bug** + lo diagnosticó + dejó el fix documentado: ejecutar el fix como Nivel 0/1 (R10 calle) sin pedir OK adicional.
4. **Plantilla de verificación post-fix obligatoria** para código SSR de Next.js:

```bash
# Después de R27 (kill + restart):
sudo -n -u jesuserondon bash -lc 'cd <proyecto> && rm -rf .next && npx next build'
sudo -n -u jesuserondon bash -lc 'cd <proyecto> && nohup ./node_modules/.bin/next start -p 3005 > /tmp/srv3005.log 2>&1 &'
sleep 5

# Verificar chunks↔HTML (B8 detector)
curl -s -c /tmp/cookies -X POST http://<real>:3005/api/auth/login -H 'Content-Type: application/json' -d '{"email":"<x>","password":"<y>"}'
curl -s -b /tmp/cookies -L http://<real>:3005/<ruta> -o /tmp/page.html
for chunk in $(grep -oE '/_next/static/chunks/[^"]+\.js' /tmp/page.html | sort -u); do
  disk="<proyecto>${chunk//\/_next\//\/.next/}"
  [ ! -f "$disk" ] && echo "MISSING $chunk" && exit 1
done
echo "OK chunks coherentes"
```

## Caso real verificado (2026-06-18 22:10-23:00 VE)

El qa-visual `t_980c492c` descubrió B8 cuando yo ya había enviado "fix B1+B3 OK" al usuario. Ejecuté R28 + R-B8 completo (kill + rm + build + restart + verificación chunks), server :3005 ahora sirve bundle limpio (BUILD_ID=Qjj0J8l760FsDO5p-WM6J, 8/8 chunks en disco).

T4''' `t_77e92369` validó: **desktop GO** ✅, **mobile/tablet con regresiones nuevas B9-B14** ❌ (NO mi culpa — son problemas reales del responsive que el qa-visual ya diagnosticó y propuso fixes en `t_7c2f4eb5`).

## Por qué importa

Cuando el qa-visual detecta un bug post-fix, NO es "falso positivo". Es **evidencia de una capa que yo no validé**. Defenderme del qa-visual = defender R-15 violation = erosionar la cadena de calidad que el usuario pidió con "obtener la mayor calidad".

## Síntoma de violación

Si MentorIA dice "el qa-visual está exagerando" o "el bug no es real" cuando el qa-visual mostró screenshots + reporte + diagnóstico, **AP15 violada**. Reabrir, ejecutar el fix del qa-visual, no defender.

## Referencias cruzadas

- **R-B8 (case study completo)**: `references/r27-b8-case-study.md`
- **R27**: `references/r27-server-stale-build-nextjs.md`
- **R28 (permisos mixtos)**: en SKILL.md
- **R5b (memoria contaminada + master 2FA)**: `references/r5b-master-2fa-verification.md`
- **R15 (cierre honesto)**: en SKILL.md
- **R17 (systemd vs kill)**: en SKILL.md
- **R23 (qa vs qa-visual)**: `references/r23-qa-vs-qa-visual-profile-mismatch.md`