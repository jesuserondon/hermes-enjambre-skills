#!/usr/bin/env python3
"""Envía un email con adjuntos usando la Gmail API directamente.

Por qué existe: la skill `google-workspace` (google_api.py) tiene `gmail send`
que NO soporta --attachments. Si se usa `$GAPI gmail send ...` con archivos
en Drive, el correo sale sin adjuntos aunque el cuerpo diga "Adjunto los
archivos..." — esto es un bug operacional CRÍTICO detectado 2026-06-12 con
Antonio. La regla de Jesús es: nunca enviar un email que diga "adjunto X"
si X no va realmente adjunto.

Uso:
    python3 send_email_with_attachments.py \
        --to destino@ejemplo.com \
        --subject "Asunto literal" \
        --body-file /ruta/al/cuerpo.txt \
        --attachment /ruta/al/archivo1.pdf \
        --attachment /ruta/al/archivo2.html

    # O pasar el cuerpo inline:
    python3 send_email_with_attachments.py \
        --to destino@ejemplo.com \
        --subject "Asunto" \
        --body "Texto del cuerpo en literal" \
        --attachment /ruta/al/archivo.pdf

    # Con cuenta Workspace específica:
    python3 send_email_with_attachments.py \
        --to destino@ejemplo.com \
        --subject "..." \
        --body "..." \
        --from-header "Jesús Rondón <JRondon@tumentesabia.com>" \
        --attachment /path/file.pdf

Requisitos:
- Token OAuth en ~/.hermes/google_token.json con scope gmail.send
- pip install google-auth google-auth-oauthlib google-api-python-client
"""

import os
import sys
import argparse
import base64
import mimetypes
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
DEFAULT_TOKEN=*** ".hermes", "google_token.json")
DEFAULT_FROM = "JRondon@tumentesabia.com"


def get_service(token_path):
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def build_message(to, subject, body, attachment_paths, from_header=DEFAULT_FROM):
    msg = MIMEMultipart()
    msg["To"] = to
    msg["Subject"] = subject
    msg["From"] = from_header
    msg.attach(MIMEText(body, "plain", "utf-8"))

    for path in attachment_paths:
        if not os.path.exists(path):
            raise FileNotFoundError(f"No existe: {path}")
        ctype, encoding = mimetypes.guess_type(path)
        if ctype is None or encoding is not None:
            ctype = "application/octet-stream"
        maintype, subtype = ctype.split("/", 1)
        with open(path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            "attachment",
            filename=os.path.basename(path),
        )
        msg.attach(part)
    return msg


def send(to, subject, body, attachment_paths, from_header=DEFAULT_FROM, token_path=DEFAULT_TOKEN):
    service = get_service(token_path)
    msg = build_message(to, subject, body, attachment_paths, from_header)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return service.users().messages().send(userId="me", body={"raw": raw}).execute()


def main():
    p = argparse.ArgumentParser(
        description="Envía email con adjuntos (Gmail API directo)."
    )
    p.add_argument("--to", required=True, help="Destinatario")
    p.add_argument("--subject", required=True, help="Asunto literal")
    p.add_argument("--body", help="Cuerpo del email en literal. Si se omite, usar --body-file.")
    p.add_argument("--body-file", help="Ruta a archivo con el cuerpo del email.")
    p.add_argument("--attachment", action="append", required=True,
                   help="Ruta a adjunto. Se puede repetir N veces.")
    p.add_argument("--from-header", default=DEFAULT_FROM,
                   help="From personalizado. Default: JRondon@tumentesabia.com")
    p.add_argument("--token", default=DEFAULT_TOKEN, help="Ruta al token OAuth")
    args = p.parse_args()

    if not args.body and not args.body_file:
        print("ERROR: --body o --body-file es obligatorio", file=sys.stderr)
        sys.exit(2)
    body = args.body or open(args.body_file, encoding="utf-8").read()

    for path in args.attachment:
        if not os.path.exists(path):
            print(f"ERROR: adjunto no existe: {path}", file=sys.stderr)
            sys.exit(2)

    try:
        result = send(
            to=args.to, subject=args.subject, body=body,
            attachment_paths=args.attachment,
            from_header=args.from_header, token_path=args.token,
        )
        print(f"OK id={result.get('id')} threadId={result.get('threadId')} adjuntos={len(args.attachment)}")
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
