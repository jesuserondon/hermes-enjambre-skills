#!/usr/bin/env python3
"""Send an email with one or more file attachments via the Gmail API directly.

Why this exists: the bundled google_api.py wrapper's `gmail send` does NOT
support attachments (no --attachments flag). Use this script when the email
body says "adjunto / te envío / attached / file attached". The hard rule is:
NEVER put attachment language in the body unless the MIME payload actually
carries the files.

Usage:
    python3 send_email_attachments.py \\
        --to user@example.com \\
        --subject "Report" \\
        --body "Attached: Q4 numbers" \\
        --attachments "/path/a.pdf,/path/b.html"

After sending, VERIFY the message actually carries the attachments by reading
it back and walking payload.parts looking for entries with non-empty
`filename`. A return value of `{'id': '...'}` is NOT proof.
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
TOKEN_PATH = os.path.join(
    os.path.expanduser("~"), ".hermes", "google_token.json"
)
DEFAULT_FROM = "JRondon@tumentesabia.com"


def get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def build_message(to, subject, body, paths, from_header=None):
    msg = MIMEMultipart()
    msg["To"] = to
    msg["Subject"] = subject
    msg["From"] = from_header or DEFAULT_FROM
    msg.attach(MIMEText(body, "plain", "utf-8"))
    for path in paths:
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        ctype, enc = mimetypes.guess_type(path)
        if ctype is None or enc is not None:
            ctype = "application/octet-stream"
        mtype, stype = ctype.split("/", 1)
        with open(path, "rb") as f:
            data = f.read()
        part = MIMEBase(mtype, stype)
        part.set_payload(data)
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition", "attachment", filename=os.path.basename(path)
        )
        msg.attach(part)
    return msg


def send(to, subject, body, paths, from_header=None):
    service = get_service()
    msg = build_message(to, subject, body, paths, from_header)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return service.users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--to", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--attachments", required=True, help="comma-separated paths")
    p.add_argument("--from-header", default=None)
    args = p.parse_args()
    paths = [x.strip() for x in args.attachments.split(",") if x.strip()]
    for path in paths:
        if not os.path.exists(path):
            print(f"ERROR: no existe: {path}", file=sys.stderr)
            sys.exit(2)
    result = send(args.to, args.subject, args.body, paths, args.from_header)
    print(f"OK id={result.get('id')} threadId={result.get('threadId')}")
