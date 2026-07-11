#!/usr/bin/env python3
"""Create a Calendar event with Google Meet attached, via the Calendar API directly.

Why this exists: the bundled google_api.py wrapper's `calendar create` does NOT
add `conferenceData` by default. The event is created without a Meet link even
if the body says "videollamada" or "Meet incluido". Use this script to create
the event with Meet in ONE call so the attendee gets the invitation with the
link from the start (avoids the two-step create-then-patch flow).

Usage:
    python3 calendar_create_with_meet.py \\
        --summary "Clases con Antonio" \\
        --start 2026-06-13T05:00:00-04:00 \\
        --end 2026-06-13T06:00:00-04:00 \\
        --description "9na hora de clases" \\
        --attendees "antonio@example.com" \\
        --timezone "America/Caracas"

Returns: event_id, hangoutLink, htmlLink.

To PATCH an existing event (add Meet after the fact):
    python3 calendar_create_with_meet.py --patch EVENT_ID
"""
import os
import sys
import argparse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
TOKEN_PATH=***    os.path.expanduser("~"), ".hermes", "google_token.json"
)
DEFAULT_TZ = "America/Caracas"


def get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def build_event_body(summary, start, end, description, attendees, timezone):
    body = {
        "summary": summary,
        "description": description or "",
        "start": {"dateTime": start, "timeZone": timezone},
        "end": {"dateTime": end, "timeZone": timezone},
        "conferenceData": {
            "createRequest": {
                "requestId": f"meet-{summary[:20].replace(' ', '-').lower()}-{start}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }
    if attendees:
        body["attendees"] = [{"email": a.strip()} for a in attendees.split(",") if a.strip()]
    return body


def create(summary, start, end, description, attendees, timezone):
    service = get_service()
    body = build_event_body(summary, start, end, description, attendees, timezone)
    return service.events().insert(
        calendarId="primary",
        body=body,
        conferenceDataVersion=1,  # REQUIRED — without it, conferenceData is ignored
        sendUpdates="all",  # email invitation goes out to all attendees
    ).execute()


def patch(event_id):
    service = get_service()
    return service.events().patch(
        calendarId="primary",
        eventId=event_id,
        body={
            "conferenceData": {
                "createRequest": {
                    "requestId": f"meet-patch-{event_id}",
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            }
        },
        conferenceDataVersion=1,
        sendUpdates="all",
    ).execute()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--summary", help="Event title (required for create)")
    p.add_argument("--start", help="ISO 8601 with offset, e.g. 2026-06-13T05:00:00-04:00")
    p.add_argument("--end", help="ISO 8601 with offset")
    p.add_argument("--description", default="")
    p.add_argument("--attendees", default="", help="comma-separated emails")
    p.add_argument("--timezone", default=DEFAULT_TZ)
    p.add_argument("--patch", help="Event ID to add Meet to (skips create args)")
    args = p.parse_args()

    if args.patch:
        result = patch(args.patch)
    else:
        for required in ("summary", "start", "end"):
            if not getattr(args, required):
                print(f"ERROR: --{required} is required for create", file=sys.stderr)
                sys.exit(2)
        result = create(
            args.summary, args.start, args.end,
            args.description, args.attendees, args.timezone,
        )

    print(f"id={result.get('id')}")
    print(f"hangout={result.get('hangoutLink')}")
    print(f"htmlLink={result.get('htmlLink')}")
    cd = result.get("conferenceData", {})
    for ep in cd.get("entryPoints", []):
        print(f"  {ep.get('entryPointType')}: {ep.get('uri')}")
