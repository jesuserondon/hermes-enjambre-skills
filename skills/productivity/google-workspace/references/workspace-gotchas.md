# Google Workspace gotchas — session-validated quirks

These are the non-obvious traps that cost time during real operations. Apply BEFORE assuming a Google Workspace skill call will work.

## 1. The dual-token gotcha (the most expensive mistake in this category)

There are **two separate Google OAuth tokens** in `~/.hermes/`, and they belong to **different accounts** with different purposes. Confusing them is the #1 source of "it works locally but reads the wrong mailbox" bugs.

| File | Account | Purpose | Who uses it |
|---|---|---|---|
| `~/.hermes/google_token.json` | `JRondon@tumentesabia.com` (Workspace) | The `google-workspace` skill (Gmail, Calendar, Drive, Contacts, Docs, Sheets) | MentorIA when handling Calendar/Drive/Gmail/Contacts |
| `~/.hermes/auth/google_oauth.json` | `recapchasrondon01@gmail.com` (personal) | Gemini Pro fallback OAuth | The Gemini fallback path in `gemini-2.5-pro` via `google-gemini-cli` |

**The trap**: both files have the same JSON shape and both say `"access": "ya29..."`. A casual `cat` won't tell you which account you're holding. ALWAYS inspect the `email` field (workspace token has it as a top-level key) or the `client_id` (different per project).

**How to detect which account a token belongs to:**
```bash
jq -r '.email // .client_id' ~/.hermes/google_token.json
jq -r '.email // .client_id' ~/.hermes/auth/google_oauth.json
```

**Why this matters**: the user discovered this the hard way. If you call `drive.files().list()` with the WRONG token (the Gemini one), you get results from `recapchasrondon01@gmail.com`, NOT from the Workspace account. Subtle, no error, completely wrong data.

**The `google-workspace` skill (the bundled one) is wired to `google_token.json` by default** — that's the Workspace account. If you want Gemini OAuth flow, use `google-gemini-cli auth`, NOT the workspace skill's setup.

## 2. Drive `get_media` fails on Google-native Docs (the 403 trap)

You try to download a Google Doc with:
```python
drive.files().get_media(fileId=FILE_ID)  # 403 "Only files with binary content can be downloaded"
```

**Why**: the file is a Google Doc (`application/vnd.google-apps.document`), not a binary file. `get_media` only works for files that have raw bytes (PDFs, images, etc.). Google-native formats must be **exported**.

**Fix**:
```python
request = drive.files().export_media(
    fileId=FILE_ID,
    mimeType="text/markdown"  # or "text/plain", "application/pdf", etc.
)
```

`mimeType` for export must be one Google can convert to. Common choices:
- Docs → `text/markdown`, `text/plain`, `application/pdf`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document` (docx)
- Sheets → `text/csv`, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (xlsx)
- Slides → `application/pdf`, `application/vnd.openxmlformats-officedocument.presentationml.presentation` (pptx)
- Drawings → `image/png`, `image/svg+xml`

**Easier alternative**: use the bundled CLI wrapper:
```bash
$GAPI drive download DOC_ID --export-mime text/markdown --output ~/doc.md
```
It handles the export automatically.

## 3. Contacts API is the canonical source, not Gmail search

When the user asks "what's Joel Hernandez's email?", the instinct is to search Gmail. **Wrong tool.** Gmail search finds emails BY/FROM that person, not their contact card. The right tool is the People API (Contacts).

```python
from googleapiclient.discovery import build
contacts = build("people", "v1", credentials=creds, cache_discovery=False)
results = contacts.people().searchContacts(
    query="Joel Hernandez",
    readMask="names,emailAddresses,phoneNumbers,organizations"
).execute()
```

**Why this matters**: a Gmail search for "joel" returned 3 results — but the actual contact card has the canonical email `gerencia@setecindca.com.ve`. If you grabbed the email from a Gmail signature, you might have an out-of-date address, a forwarded address, or a wrong one entirely. The People API is the source of truth.

**Ordering rule**: People API → Gmail signatures → ask the user. Never the reverse.

## 4. Calendar event times MUST include timezone offset

Creating an event with `2026-06-05T13:00:00` (no offset) gets interpreted as UTC or fails entirely. Always use `2026-06-05T13:00:00-04:00` or `2026-06-05T17:00:00Z`.

The right helper for Venezuela:
```python
import datetime
# VE is UTC-4 year-round (no DST)
def ve_iso(year, month, day, hour, minute=0):
    return f"{year}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00-04:00"
```

## 5. `gws` CLI is preferred but optional

If `gws` (the official Google Workspace CLI) is on PATH, the `google_api.py` wrapper prefers it for broader coverage. Otherwise it falls back to the bundled Python implementation. Don't assume `gws` is installed just because the skill is loaded — check with `which gws` or `gws --version` first if you need a feature the bundled wrapper doesn't expose (e.g. complex Gmail filters, Calendar ACLs).

## 6. `gmail send` does NOT support attachments in the bundled wrapper (validated 2026-06-12)

The CLI's `gmail send` argparse does NOT have `--attachments`. If you call it with body text that says "Adjunto X" or "Te envío el archivo", the email goes out **with no attachment** — the user receives a lie.

**Symptom**: email body mentions an attachment, but the recipient (or the SENT folder) shows 0 attachments.

**Verification before sending** (do this BEFORE showing the user the preview):
```bash
$GAPI gmail send --help
```
If `--attachments` is not in the output, do NOT use the wrapper for attachment-bearing emails.

**Workaround** (proven working): use the Gmail API directly with MIME multipart. The full script lives at `scripts/send_email_attachments.py` and accepts:
```bash
python3 scripts/send_email_attachments.py \
  --to "user@example.com" \
  --subject "..." \
  --body "..." \
  --attachments "/path/a.pdf,/path/b.html"
```

**Always verify the message went out WITH attachments** after sending:
```python
# Recursive walk of the Gmail message payload, looking for parts with filenames
# See scripts/verify_attachments.py for the full snippet
```
A return value of `{'id': '...'}` is NOT proof. You must read the message back and walk the `payload.parts` tree, listing every entry where `filename` is non-empty.

**Why this matters**: the user caught the agent sending "Adjunto los 3 archivos…" with zero files attached, which is worse than not sending the email at all. Hard rule: **NEVER put "adjunto / te envío / attached" in an email body unless you have verified the attachment is in the MIME payload.**

## 7. `calendar create` does NOT auto-generate Google Meet (validated 2026-06-12)

The CLI's `calendar create` does NOT add `conferenceData` by default. The event is created without a Meet link, even if the user's body text says "Agendo el link por calendario" or "Meet incluido".

**Symptom**: Calendar event exists, attendee receives the invitation, but there's no `hangoutLink` and no `conferenceData.entryPoints`. The user has to manually click "Add Google Meet" in the UI.

**Fix** (add Meet to an existing event, or always create with it):
```python
event_patch = {
    'conferenceData': {
        'createRequest': {
            'requestId': 'meet-<unique-tag>',
            'conferenceSolutionKey': {'type': 'hangoutsMeet'}
        }
    }
}
service.events().patch(
    calendarId='primary',
    eventId=EVENT_ID,
    body=event_patch,
    conferenceDataVersion=1  # REQUIRED — without it, conferenceData is ignored
).execute()
```

The `conferenceDataVersion=1` flag is mandatory. Without it, Google silently drops the conference data and the event has no Meet.

**Default rule for all new events**: if the user mentions "videollamada", "Meet", "Zoom", "reunión virtual", "videoconferencia", or any similar term, ALWAYS add Meet in the same `create` call. Do not create a plain event and patch later — the attendee will receive the bare invitation first.

**Helper script**: see `scripts/calendar_create_with_meet.py` for a complete `calendar create` replacement that always attaches Meet.

## 8. Gmail CC/Bcc DOES work via `gmail send` — do not assume it does not (corrected 2026-06-13)

**The wrong assumption**: A previous version of this file (and earlier skill notes) claimed that putting `Cc:` in the MIME headers of `gmail.send(userId="me", body={"raw": raw})` does not deliver to Cc recipients — that you must add them to the request body. **This is wrong.** Confirmed by direct user feedback 2026-06-13: an email sent with `gmail send --cc cruzavilaf@gmail.com --to andrea@...` (and the Cc header in the MIME) DID deliver to both To and Cc recipients.

**The actual behavior**: Gmail API `users().messages().send(userId="me", body={"raw": raw})` DOES respect the `Cc` and `Bcc` headers in the raw MIME payload. Recipients in those headers receive the message. You do not need to add them to the `to` parameter of the request body.

**What IS true**:
- `gmail send` (in `google_api.py`) accepts `--cc` and `--bcc` flags and sets the headers correctly. Verified working.
- The helper `scripts/send_with_attachments_cc.py` exists with the same `--cc`/`--bcc`/`--attachments` interface. Verified working.
- `gmail get` (read-back verification) returns a simplified JSON that **omits** the `Cc` field from its output. This is a `gmail get` output limitation, NOT proof that the message has no Cc. **Do not conclude "Cc failed" just because `gmail get` doesn't echo it back.** To verify Cc delivery, check the recipient's actual mailbox (the source of truth) or decode the raw MIME payload directly.

**Lesson learned (hard rule)**: when verifying a sent email that has a Cc/Bcc recipient, do NOT rely on the `gmail get` output. The output of `gmail get` is incomplete (omits Cc, Bcc, parts, attachments in its summary view). Either:
1. Ask the recipient directly (4-ojos, slowest but most reliable).
2. Decode the raw MIME payload with `email.message_from_bytes(base64.urlsafe_b64decode(raw))` and walk `msg.get("Cc")` / `msg.get("Bcc")` headers.
3. Use `users().messages().get(format="raw")` and parse the base64url-decoded payload.

**Incident reference**: 2026-06-13 ~10:39 VE — sent cotización to Andrea La Torre (andypepunto@gmail.com) with Cc Cruz Ávila (cruzavilaf@gmail.com). Based on `gmail get` not echoing the Cc field, the agent concluded Cc failed and re-sent a duplicate "[CC]" email to Cruz. The user then reported: "Cruz me dijo que le llegaron dos correos" — confirming the original Cc DID work, and the second "[CC]" email was unnecessary. The re-send caused user-visible duplicate and confused the recipient. **This was the agent's mistake, not a skill bug.**
