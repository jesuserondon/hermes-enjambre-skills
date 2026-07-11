---
name: google-workspace-email-deliverability
description: Diagnosticar y arreglar problemas de entrega de correo (cae en spam, no llega) en dominios de Google Workspace. Aplica cuando un correo desde cuenta corporativa (@dominio.com) no llega a Gmail/Outlook/Yahoo o cae en spam. Cubre verificación de SPF, DKIM, DMARC y publicación del registro correcto.
version: 1.0.0
author: MentorIA
license: MIT
metadata:
  hermes:
    tags: [email, deliverability, dns, google-workspace, dkim, spf, dmarc]
---

# Google Workspace Email Deliverability Diagnostic

Cuando un correo desde Google Workspace no llega al destinatario o cae en spam, el problema casi siempre es uno de tres: SPF, DKIM o DMARC. Esta skill es el flujo de diagnóstico + arreglo.

## Cuándo usar esta skill

- Correo sale de "Enviados" (SENT label) pero destinatario no lo recibe
- Correo llega a Spam/Promociones del destinatario
- Correo rebota con error "550 5.7.26 ... DMARC policy" o similar
- Gmail muestra candado rojo al lado del From en el mensaje

## Paso 1: Diagnóstico DNS rápido

Ejecutar las 4 consultas y comparar contra lo esperado:

```bash
# MX — debe apuntar a Google
dig MX dominio.com +short
# Esperado: 1 ASPMX.L.GOOGLE.com. (u otro MX de Google)

# SPF — debe incluir _spf.google.com
dig TXT dominio.com +short | grep spf
# Esperado: "v=spf1 ... include:_spf.google.com ... ~all" o "-all"

# DKIM — debe existir el selector que Google Admin generó
dig TXT google._domainkey.dominio.com +short
# Si vacío → DKIM no publicado (causa #1 más común)
# Si tiene valor → verificar que sea la clave RSA actual

# DMARC — revisar modo de enforcement
dig TXT _dmarc.dominio.com +short
# p=none: monitorización, no afecta entrega
# p=quarantine: cae en spam si SPF/DKIM fallan
# p=reject: rebota si SPF/DKIM fallan
# aspf=s/r: modo de alineamiento SPF (s=estricto)
# adkim=s/r: modo de alineamiento DKIM (s=estricto)
```

## Paso 2: Identificar qué falta

| Resultado | Diagnóstico | Acción |
|---|---|---|
| DKIM vacío | Google no tiene firma válida para el dominio | Generar clave en Google Admin → Gmail → Authenticate email |
| DMARC `aspf=s` sin DKIM | Gmail receptor rechaza por DMARC estricto aunque SPF esté OK | Publicar DKIM TXT en DNS |
| SPF no incluye `_spf.google.com` | Google no autorizado a enviar | Agregar `include:_spf.google.com` al SPF |

## Paso 3: Generar DKIM en Google Admin

1. https://admin.google.com → Apps → Google Workspace → Gmail
2. "Authenticate email" (Autenticar correo)
3. Seleccionar dominio
4. "Generate new record"
5. Google muestra un valor que empieza con `v=DKIM1; k=rsa; p=...`

**⚠️ PITFALL CRÍTICO: NO asumas CNAME.**

Google tiene DOS esquemas DKIM:
- **Esquema TXT (legacy y muchos dominios actuales):** Google muestra "ingresa el siguiente **registro TXT**" y un valor `v=DKIM1; k=rsa; p=MIIB...`. Tipo en DNS: **TXT**.
- **Esquema CNAME (rotación automática, post-2023 algunos dominios):** Google muestra un target tipo `google._domainkey.dominio.com.cdn.cloudflare.net` o `.at.hover.com`. Tipo en DNS: **CNAME**.

**REGLA: si Google Admin dice "registro TXT", es TXT literal. Si dice "CNAME", es CNAME. Nunca asumas — lee lo que dice la UI.**

## Paso 4: Publicar en el proveedor DNS

### Si es Cloudflare (caso común)

| Campo | TXT | CNAME |
|---|---|---|
| Tipo | TXT | CNAME |
| Nombre | `google._domainkey` | `google._domainkey` |
| Contenido (TXT) | `v=DKIM1; k=rsa; p=...` (string completo) | — |
| Destino (CNAME) | — | target que dio Google |
| TTL | Auto (= 300s, propaga rápido) | Auto |
| Proxy | DNS only (gris, NUNCA naranja) | DNS only (gris) |

⚠️ DKIM con proxy Cloudflare activado se rompe. Siempre gris.

### Si es GoDaddy, Hostgator, Namecheap

Mismo concepto, UI diferente. Tipo TXT o CNAME según paso 3.

## Paso 5: Verificar propagación

```bash
# Esperar 5-15 min (Cloudflare TTL=300s)
dig TXT google._domainkey.dominio.com +short

# Si vacío, consultar autoritativos directamente:
dig TXT google._domainkey.dominio.com @chance.ns.cloudflare.com +short

# Si autoritativos responden pero públicos no → propagación en curso
```

Volver a Google Admin → Authenticate email → clic en "Start verification" (o "Iniciar autenticación"). Si está OK, check verde.

## Paso 6: Test multi-destino post-arreglo

Después de autenticar, enviar correo de prueba a:
- Una dirección Gmail personal (la del propio usuario)
- Una dirección Outlook/Hotmail
- Una dirección Yahoo
- mail-tester.com (da score 1-10)

Si llega a todos → problema resuelto.
Si Gmail sigue en spam pero otros OK → DMARC enforcement específico de Gmail (raro, revisar BIMI).
Si todos caen en spam → problema de reputación de IP (verificar blacklists en mxtoolbox.com/blacklists.aspx).

## Diagnóstico adicional vía Gmail API

Para extraer headers del último envío y ver el resultado de autenticación:

```python
import json, urllib.request
# ... (refresh token, luego:)
req = urllib.request.Request(
    f'https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg_id}?format=metadata&metadataHeaders=Authentication-Results&metadataHeaders=From&metadataHeaders=To',
    headers={'Authorization': f'Bearer {access_token}'}
)
```

El header `Authentication-Results` muestra `dkim=pass`/`fail`, `spf=pass`/`fail`, `dmarc=pass`/`fail`. Es la fuente de verdad.

## Causas especiales que NO son DNS

- **IP de Google en blacklists** (raro pero posible): mxtoolbox.com/blacklists.aspx
- **Reputación de la cuenta de envío**: si usuarios marcan como spam correos de la misma cuenta
- **Contenido del correo**: muchos adjuntos, links a sitios flagged, palabras de spam
- **BIMI no configurado**: ayuda a reputación visual pero no es obligatorio

## Resumen de pitfall

1. Asumir CNAME cuando Google dijo TXT → 30+ minutos de debugging perdido
2. Cloudflare Proxy naranja en DKIM → firma rota
3. No consultar DNS autoritativo cuando el público no responde → pensar que no propagó cuando sí
4. Olvidar que DMARC en `aspf=s` exige DKIM, no solo SPF
