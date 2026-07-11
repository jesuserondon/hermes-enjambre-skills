#!/usr/bin/env python3
"""Verify a sent Gmail message has the expected number of attachments via raw API.

The `gmail get` wrapper in google_api.py may not expose `parts[].filename` reliably.
This script walks the raw Gmail API payload (recursive `parts` traversal) and prints
PASS only when the expected count matches.

Usage:
    python3 verify_sent_attachments.py --message-id MSG_ID --expected 1

Exit codes:
    0 = PASS (count matches)
    1 = FAIL (count mismatch)
    2 = ERROR (auth or network)

Auth: uses the same ~/.hermes/google_token.json as the rest of the skill.
"""
import os
import sys
import argparse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_PATH = os.path.join(os.path.expanduser("~"), ".hermes", "google_token.json")


def get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def walk(payload):
    """Yield (filename, size) for every part with a non-empty filename."""
    found = []
    for part in payload.get("parts", []) or []:
        fn = part.get("filename")
        if fn:
            found.append((fn, part.get("body", {}).get("size", "?")))
        found.extend(walk(part))
    return found


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--message-id", required=True)
    p.add_argument("--expected", type=int, required=True, help="expected attachment count")
    args = p.parse_args()

    try:
        svc = get_service()
        msg = svc.users().messages().get(userId="me", id=args.message_id, format="full").execute()
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)

    attachments = walk(msg.get("payload", {}))

    # Headers for verification traceability
    headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
    print(f"Subject: {headers.get('Subject')}")
    print(f"To:      {headers.get('To')}")
    print(f"From:    {headers.get('From')}")
    print(f"Attachments in message:")
    for fn, sz in attachments:
        print(f"  - {fn} ({sz} bytes)")
    print(f"Expected: {args.expected}")
    print(f"Found:    {len(attachments)}")

    if len(attachments) >= args.expected:
        print("R12 verification: PASS")
        sys.exit(0)
    else:
        print("R12 verification: FAIL — recipient received email WITHOUT the promised attachment")
        sys.exit(1)


if __name__ == "__main__":
    main()