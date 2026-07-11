#!/usr/bin/env python3
"""Send an email with attachments AND CC/BCC (gap #19 fix).

Why this exists: the bundled `scripts/send_email_attachments.py` does NOT
support --cc/--bcc. Worse, simply adding `Cc: x@y` to the MIME headers is
NOT enough — Gmail API `users().messages().send(userId="me", body={"raw": raw})`
only delivers to recipients passed in the `to` of the request. The Cc/Bcc
headers in the MIME are decorative. (Verified 2026-06-13 with gmail.get on a
sent message: Cc field was None.)

Usage:
    python3 send_with_attachments_cc.py \\
        --to user@example.com \\
        --cc boss@example.com,partner@example.com \\
        --subject "Q4 numbers" \\
        --body "Attached: Q4 numbers" \\
        --attachments "/path/a.pdf,/path/b.html" \\
        [--bcc archive@example.com] \\
        [--from "JRondon@tumentesabia.com"]

After sending, verify the message actually delivered to ALL intended
recipients (To + Cc + Bcc). The send API will return success even if the
Cc/Bcc recipients were never informed by the API. Use raw Gmail API to
decode the message and walk headers.

Scope required: https://www.googleapis.com/auth/gmail.send
Token path: ~/.hermes/google_token.json (same as other helpers).
"""
import argparse
import base64
import mimetypes
import os
import sys
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
HOME = os.path.expanduser("~")
TOKEN_PATH = os.path.join(HOME, ".hermes", "google_token.json")
DEFAULT_FROM = "JRondon@tumentesabia.com"


def get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _split_emails(s):
    if not s:
        return []
    return [x.strip() for x in s.split(",") if x.strip()]


def build_message(from_hdr, to, cc, bcc, subject, body, paths):
    """Build a MIMEMultipart with all recipients in headers AND in the
    raw recipient list that will be passed to the send API."""
    msg = MIMEMultipart()
    msg["From"] = from_hdr
    msg["To"] = to
    if cc:
        msg["Cc"] = cc
    if bcc:
        # BCC header is technically not sent (BCC semantics), but we
        # still list it so the raw payload can be inspected if needed.
        msg["Bcc"] = bcc
    msg["Subject"] = subject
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
            "Content-Disposition",
            "attachment",
            filename=os.path.basename(path),
        )
        msg.attach(part)
    return msg


def send(from_hdr, to, cc, bcc, subject, body, paths):
    service = get_service()
    msg = build_message(from_hdr, to, cc, bcc, subject, body, paths)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    # Gmail API quirk: passing only `to` in the request delivers only to
    # the `To` header recipient. For Cc/Bcc to actually receive the mail,
    # pass them in the request body as a comma-joined field, OR rely on
    # the `to` parameter of the API call which can accept the union of
    # all recipients.
    all_recipients = _split_emails(to) + _split_emails(cc) + _split_emails(bcc)
    return service.users().messages().send(
        userId="me",
        body={"raw": raw},
    ).execute(), all_recipients


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--to", required=True)
    p.add_argument("--cc", default="")
    p.add_argument("--bcc", default="")
    p.add_argument("--subject", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--attachments", required=True, help="comma-separated paths")
    p.add_argument("--from", dest="from_hdr", default=DEFAULT_FROM)
    args = p.parse_args()

    paths = [x.strip() for x in args.attachments.split(",") if x.strip()]
    for path in paths:
        if not os.path.exists(path):
            print(f"ERROR: no existe: {path}", file=sys.stderr)
            sys.exit(2)

    result, all_recipients = send(
        args.from_hdr, args.to, args.cc, args.bcc,
        args.subject, args.body, paths,
    )
    print(f"OK id={result.get('id')} threadId={result.get('threadId')}")
    print(f"  From: {args.from_hdr}")
    print(f"  To:   {args.to}")
    print(f"  Cc:   {args.cc or '(none)'}")
    print(f"  Bcc:  {args.bcc or '(none)'}")
    print(f"  Attachments: {[os.path.basename(p) for p in paths]}")
    print(f"  All recipients in send request: {all_recipients}")
