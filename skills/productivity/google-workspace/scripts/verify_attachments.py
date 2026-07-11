#!/usr/bin/env python3
"""Verify that a sent Gmail message actually carries attachments.

Why this exists: `gmail send` returns `{'id': '...', 'threadId': '...'}` even
when no attachments are present. To prove the email really has files attached,
read the message back with `format='full'` and walk the `payload.parts` tree,
listing every entry with a non-empty `filename`. Print PASS only if the
expected count matches.

Usage:
    python3 verify_attachments.py --message-id MSG_ID --expected 3
"""
import os
import sys
import argparse
import base64
import json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_PATH=***    os.path.expanduser("~"), ".hermes", "google_token.json"
)


def get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def walk(payload):
    """Yield (filename, size) tuples for every part with a filename."""
    for part in payload.get("parts", []) or []:
        fn = part.get("filename")
        if fn:
            size = part.get("body", {}).get("size", "?")
            yield (fn, size)
        # Recurse into nested multipart containers
        for inner in walk(part):
            yield inner


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--message-id", required=True)
    p.add_argument("--expected", type=int, required=True)
    args = p.parse_args()

    service = get_service()
    msg = service.users().messages().get(
        userId="me", id=args.message_id, format="full"
    ).execute()

    found = list(walk(msg.get("payload", {})))
    print(f"Adjuntos encontrados: {len(found)}")
    for fn, size in found:
        print(f"  - {fn} ({size} bytes)")

    if len(found) != args.expected:
        print(f"\nFAIL: esperados {args.expected}, encontrados {len(found)}")
        sys.exit(1)
    print(f"\nPASS: {args.expected} adjuntos verificados")
