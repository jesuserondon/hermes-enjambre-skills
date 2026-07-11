---
name: google-workspace
description: "Gmail, Calendar, Drive, Docs, Sheets via gws CLI or Python."
version: 1.4.0
author: Nous Research
license: MIT
platforms: [linux, macos, windows]
required_credential_files:
  - path: google_token.json
    description: Google OAuth2 token (created by setup script)
  - path: google_client_secret.json
    description: Google OAuth2 client credentials (downloaded from Google Cloud Console)
metadata:
  hermes:
    tags: [Google, Gmail, Calendar, Drive, Sheets, Docs, Contacts, Email, OAuth]
    homepage: https://github.com/NousResearch/hermes-agent
    related_skills: [himalaya]
---

# Google Workspace

Gmail, Calendar, Drive, Contacts, Sheets, and Docs — through Hermes-managed OAuth and a thin CLI wrapper. When `gws` is installed, the skill uses it as the execution backend for broader Google Workspace coverage; otherwise it falls back to the bundled Python client implementation.

## References

- `references/gmail-search-syntax.md` — Gmail search operators (is:unread, from:, newer_than:, etc.)
- `references/workspace-gotchas.md` — **Read this BEFORE assuming the skill works.** Dual-token gotcha (Workspace vs Gemini OAuth), `get_media` 403 on Google-native Docs, Contacts > Gmail for email lookup, TZ-required ISO timestamps, `gmail send` lacking `--attachments` (use `scripts/send_email_attachments.py`), `calendar create` lacking auto-Meet (use `scripts/calendar_create_with_meet.py`).
- `references/email-deliverability.md` — SPF/DKIM/DMARC diagnostic + fix flow when corporate email lands in spam or fails to deliver. Load when the user reports `550 5.7.26` bounces, "sent but didn't arrive", or red-candado in Gmail.
- `references/known-gaps-audit-2026-06-12.md` — 18 gaps known between this CLI and the full Google Workspace API surface (3 critical, 7 high, 8 medium/low). Some are unaddressed by the bundled scripts. Read before relying on undocumented behaviors.

## Scripts

- `scripts/setup.py` — OAuth2 setup (run once to authorize)
- `scripts/google_api.py` — compatibility wrapper CLI. It prefers `gws` for operations when available, while preserving Hermes' existing JSON output contract.

## First-Time Setup

The setup is fully non-interactive — you drive it step by step so it works
on CLI, Telegram, Discord, or any platform.

Define a shorthand first:

```bash
GSETUP="python ${HERMES_HOME:-$HOME/.hermes}/skills/productivity/google-workspace/scripts/setup.py"
```

### Step 0: Check if already set up

```bash
$GSETUP --check
```

If it prints `AUTHENTICATED`, skip to Usage — setup is already done.

### Step 1: Triage — ask the user what they need

Before starting OAuth setup, ask the user TWO questions:

**Question 1: "What Google services do you need? Just email, or also
Calendar/Drive/Sheets/Docs?"**

- **Email only** → They don't need this skill at all. Use the `himalaya` skill
  instead — it works with a Gmail App Password (Settings → Security → App
  Passwords) and takes 2 minutes to set up. No Google Cloud project needed.
  Load the himalaya skill and follow its setup instructions.

- **Email + Calendar** → Continue with this skill, but use
  `--services email,calendar` during auth so the consent screen only asks for
  the scopes they actually need.

- **Calendar/Drive/Sheets/Docs only** → Continue with this skill and use a
  narrower `--services` set like `calendar,drive,sheets,docs`.

- **Full Workspace access** → Continue with this skill and use the default
  `all` service set.

**Question 2: "Does your Google account use Advanced Protection (hardware
security keys required to sign in)? If you're not sure, you probably don't
— it's something you would have explicitly enrolled in."**

- **No / Not sure** → Normal setup. Continue below.
- **Yes** → Their Workspace admin must add the OAuth client ID to the org's
  allowed apps list before Step 4 will work. Let them know upfront.

### Step 2: Create OAuth credentials (one-time, ~5 minutes)

Tell the user:

> You need a Google Cloud OAuth client. This is a one-time setup:
>
> 1. Create or select a project:
>    https://console.cloud.google.com/projectselector2/home/dashboard
> 2. Enable the required APIs from the API Library:
>    https://console.cloud.google.com/apis/library
>    Enable: Gmail API, Google Calendar API, Google Drive API,
>    Google Sheets API, Google Docs API, People API
> 3. Create the OAuth client here:
>    https://console.cloud.google.com/apis/credentials
>    Credentials → Create Credentials → OAuth 2.0 Client ID
> 4. Application type: "Desktop app" → Create
> 5. If the app is still in Testing, add the user's Google account as a test user here:
>    https://console.cloud.google.com/auth/audience
>    Audience → Test users → Add users
> 6. Download the JSON file and tell me the file path
>
> Important Hermes CLI note: if the file path starts with `/`, do NOT send only the bare path as its own message in the CLI, because it can be mistaken for a slash command. Send it in a sentence instead, like:
> `The JSON file path is: /home/user/Downloads/client_secret_....json`

Once they provide the path:

```bash
$GSETUP --client-secret /path/to/client_secret.json
```

If they paste the raw client ID / client secret values instead of a file path,
write a valid Desktop OAuth JSON file for them yourself, save it somewhere
explicit (for example `~/Downloads/hermes-google-client-secret.json`), then run
`--client-secret` against that file.

### Step 3: Get authorization URL

Use the service set chosen in Step 1. Examples:

```bash
$GSETUP --auth-url --services email,calendar --format json
$GSETUP --auth-url --services calendar,drive,sheets,docs --format json
$GSETUP --auth-url --services all --format json
```

This returns JSON with an `auth_url` field and also saves the exact URL to
`~/.hermes/google_oauth_last_url.txt`.

Agent rules for this step:
- Extract the `auth_url` field and send that exact URL to the user as a single line.
- Tell the user that the browser will likely fail on `http://localhost:1` after approval, and that this is expected.
- Tell them to copy the ENTIRE redirected URL from the browser address bar.
- If the user gets `Error 403: access_denied`, send them directly to `https://console.cloud.google.com/auth/audience` to add themselves as a test user.

### Step 4: Exchange the code

The user will paste back either a URL like `http://localhost:1/?code=4/0A...&scope=...`
or just the code string. Either works. The `--auth-url` step stores a temporary
pending OAuth session locally so `--auth-code` can complete the PKCE exchange
later, even on headless systems:

```bash
$GSETUP --auth-code "THE_URL_OR_CODE_THE_USER_PASTED" --format json
```

If `--auth-code` fails because the code expired, was already used, or came from
an older browser tab, it now returns a fresh `fresh_auth_url`. In that case,
immediately send the new URL to the user and have them retry with the newest
browser redirect only.

### Step 5: Verify

```bash
$GSETUP --check
```

Should print `AUTHENTICATED`. Setup is complete — token refreshes automatically from now on.

### Notes

- Token is stored at `~/.hermes/google_token.json` and auto-refreshes.
- Pending OAuth session state/verifier are stored temporarily at `~/.hermes/google_oauth_pending.json` until exchange completes.
- If `gws` is installed, `google_api.py` points it at the same `~/.hermes/google_token.json` credentials file. Users do not need to run a separate `gws auth login` flow.
- To revoke: `$GSETUP --revoke`

## Usage

All commands go through the API script. Set `GAPI` as a shorthand:

```bash
GAPI="python ${HERMES_HOME:-$HOME/.hermes}/skills/productivity/google-workspace/scripts/google_api.py"
```

**CRITICAL CAPABILITY GAPS — Read before sending email or creating events**

The bundled `google_api.py` does NOT support several features you will assume it does. Verified by audit on 2026-06-12 (see `references/known-gaps-audit-2026-06-12.md`), extended 2026-06-13:

1. **`gmail send` has NO `--attachments` flag.** It uses `MIMEText` (single-part) and will send the body without anything attached. If your body says "Adjunto los archivos..." but you called the bundled `gmail send`, the recipient gets a lie.
   - **Workaround:** use the bundled helper `scripts/send_email_attachments.py` (builds `MIMEMultipart` + `MIMEBase` + base64, sends via raw API). See example in `references/workspace-gotchas.md`.
   - **Rule:** before calling `gmail send` for any message whose body mentions "adjunto", "adjunto los", "se adjunta", "attached", "attachment", or any reference to files — STOP and use `scripts/send_email_attachments.py` instead. Same for `gmail reply`. After sending, run `scripts/verify_sent_attachments.py --message-id <id> --expected N` to confirm the recipient actually received the attachments (the `gmail get` JSON wrapper may not expose `parts[].filename` reliably, so use the raw-API walk script).

4. **`send_email_attachments.py` has NO `--cc` or `--bcc` flags (gap #19, discovered 2026-06-13).** The helper accepts attachments but only supports a single `--to`. If you put `Cc:` in the MIME headers, **Gmail API will NOT deliver to that recipient** — `users().messages().send(userId="me", body={"raw": raw})` only delivers to recipients passed in the `to=` of the request (i.e. the `To` header). The `Cc` header is decorative. Verified by reading the sent message back with `gmail get` after a "successful" send: `Cc: None`.
   - **Workaround:** use the standalone template `scripts/send_with_attachments_cc.py` which builds a `MIMEMultipart` with explicit `--cc` / `--bcc` and includes ALL recipients in the send request (To + Cc). See example in `references/workspace-gotchas.md`.
   - **Rule (post-send verification is MANDATORY for CC):** after ANY email that includes CC/BCC, verify the message actually delivered to all intended recipients. `OK id=... threadId=...` is NOT proof. The `gmail get` JSON wrapper in `google_api.py` may not expose the `Cc` field — if you need hard verification, use the raw Gmail API: `service.users().messages().get(userId="me", id=MSG_ID, format="raw")` and decode the base64url payload, then walk `msg.get_all("Cc")`. Incident 2026-06-13 10:39 VE: Andrea La Torre received the cotización, but the CC to Cruz Ávila was silently dropped. Fallback: re-send a copy email with `[CC]` subject prefix and a body that explains "te reenvío como copia porque el sistema omitió el CC automático".

2. **`calendar create` does NOT generate Google Meet links.** It never sets `conferenceData` and never passes `conferenceDataVersion=1`. Events come out without `hangoutLink`.
   - **Workaround:** use the bundled helper `scripts/calendar_create_with_meet.py`, OR create the event first and then PATCH it with `conferenceData.createRequest` (verified recipe in `references/workspace-gotchas.md`).
   - **Rule:** if the user says "agenda una reunión", "con Meet", "videollamada", "Google Meet", or any term implying a video link — do NOT use bare `calendar create`. Use the helper or follow the patch-after-create recipe.

3. **`calendar list` has `singleEvents=True` hardcoded** — recurring events come back as flattened instances, losing the `recurrence` rule. If the user wants to see a recurring event structure, the bundled list will not show it correctly. Workaround: pass a `q=` filter that doesn't match recurring events, or use the helper.

**Verification rule (hard):** before telling the user "email sent" or "event created", if the operation involved attachments, Meet, recurrence, or any other feature in the audit-known-gaps list, follow up with a read:
- Attachments: `gmail get MSG_ID` and confirm the message has `parts[].filename`. (The `gmail get` output may omit parts; if so, use a raw API call like the one in `scripts/verify_attachments.py`.)
- Meet: `events.get(calendarId='primary', eventId=EVENT_ID)` and confirm `hangoutLink` is non-null.

**Mocks-aren't-reality rule (hard, added 2026-06-12):** a green pytest suite (even 40/40) on this skill does NOT prove production behavior matches the Google API spec. Mocks for `service.events().list()` and friends do not enforce parameter compatibility (e.g. `singleEvents=False` + `orderBy=startTime` is a real-API 400, but a mock will happily return whatever you tell it to). Concretely:
- After any patch to `google_api.py` (Fase 2 type changes), run at least one **Nivel 1 manual smoke test** per new feature against the real Google account, even if pytest is green.
- For `calendar list` specifically: test BOTH the default `singleEvents=False` (no `orderBy`) AND the override `--single-events` (with `orderBy=startTime`).
- The code-reviewer agent's checklist may miss parameter-incompatibility bugs. The fix only surfaces on real-API invocation.

**Why these are rules, not tips:** the user was burned twice on 2026-06-12 — first when the agent sent an email whose body said "Adjunto los 3 archivos" but no files were attached, then when the patched `calendar list` returned a real-API 400 that the 40/40 tests didn't catch. The user's correction was explicit: "No debiste enviar el correo si no se podían adjuntar los archivos" and "los mocks no pescan bugs de combinación de parámetros". These are now hard rules. See `references/known-gaps-audit-2026-06-12.md` for the full audit, the multi-phase patching plan, and the post-Fase-2 Nivel 1 bug report.

### Gmail

```bash
# Search (returns JSON array with id, from, subject, date, snippet)
$GAPI gmail search "is:unread" --max 10
$GAPI gmail search "from:boss@company.com newer_than:1d"
$GAPI gmail search "has:attachment filename:pdf newer_than:7d"

# Read full message (returns JSON with body text)
$GAPI gmail get MESSAGE_ID

# Send
$GAPI gmail send --to user@example.com --subject "Hello" --body "Message text"
$GAPI gmail send --to user@example.com --subject "Report" --body "<h1>Q4</h1><p>Details...</p>" --html
$GAPI gmail send --to user@example.com --subject "Hello" --from '"Research Agent" <user@example.com>' --body "Message text"

# Reply (automatically threads and sets In-Reply-To)
$GAPI gmail reply MESSAGE_ID --body "Thanks, that works for me."
$GAPI gmail reply MESSAGE_ID --from '"Support Bot" <user@example.com>' --body "Thanks"

# Labels
$GAPI gmail labels
$GAPI gmail modify MESSAGE_ID --add-labels LABEL_ID
$GAPI gmail modify MESSAGE_ID --remove-labels UNREAD
```

### Calendar

```bash
# List events (defaults to next 7 days)
$GAPI calendar list
$GAPI calendar list --start 2026-03-01T00:00:00Z --end 2026-03-07T23:59:59Z

# Create event (ISO 8601 with timezone required)
$GAPI calendar create --summary "Team Standup" --start 2026-03-01T10:00:00-06:00 --end 2026-03-01T10:30:00-06:00
$GAPI calendar create --summary "Lunch" --start 2026-03-01T12:00:00Z --end 2026-03-01T13:00:00Z --location "Cafe"
$GAPI calendar create --summary "Review" --start 2026-03-01T14:00:00Z --end 2026-03-01T15:00:00Z --attendees "alice@co.com,bob@co.com"

# Delete event
$GAPI calendar delete EVENT_ID
```

### Drive

```bash
# Search existing files
$GAPI drive search "quarterly report" --max 10
$GAPI drive search "mimeType='application/pdf'" --raw-query --max 5

# Get metadata for a single file
$GAPI drive get FILE_ID

# Upload a local file (auto-detects MIME type)
$GAPI drive upload /path/to/report.pdf
$GAPI drive upload /path/to/image.png --name "Logo.png" --parent FOLDER_ID

# Download (binary files download as-is; Google-native files export to a
# sensible default — Docs→pdf, Sheets→csv, Slides→pdf, Drawings→png)
$GAPI drive download FILE_ID
$GAPI drive download DOC_ID --output ~/doc.pdf
$GAPI drive download DOC_ID --export-mime text/plain --output ~/doc.txt

# Create a folder
$GAPI drive create-folder "Reports"
$GAPI drive create-folder "Q4" --parent FOLDER_ID

# Share
$GAPI drive share FILE_ID --email alice@example.com --role reader
$GAPI drive share FILE_ID --email alice@example.com --role writer --notify
$GAPI drive share FILE_ID --type anyone --role reader        # anyone with link
$GAPI drive share FILE_ID --type domain --domain example.com --role reader

# Delete — defaults to trash (reversible). Use --permanent to skip the trash.
$GAPI drive delete FILE_ID
$GAPI drive delete FILE_ID --permanent
```

### Contacts

```bash
$GAPI contacts list --max 20
```

### Sheets

```bash
# Create a new spreadsheet
$GAPI sheets create --title "Q4 Budget"
$GAPI sheets create --title "Inventory" --sheet-name "Stock"

# Read
$GAPI sheets get SHEET_ID "Sheet1!A1:D10"

# Write
$GAPI sheets update SHEET_ID "Sheet1!A1:B2" --values '[["Name","Score"],["Alice","95"]]'

# Append rows
$GAPI sheets append SHEET_ID "Sheet1!A:C" --values '[["new","row","data"]]'
```

### Docs

```bash
# Read
$GAPI docs get DOC_ID

# Create a new Doc (optionally seeded with body text)
$GAPI docs create --title "Meeting Notes"
$GAPI docs create --title "Draft" --body "First paragraph..."

# Append text to the end of an existing Doc
$GAPI docs append DOC_ID --text "Additional content to append"
```

## Output Format

All commands return JSON. Parse with `jq` or read directly. Key fields:

- **Gmail search**: `[{id, threadId, from, to, subject, date, snippet, labels}]`
- **Gmail get**: `{id, threadId, from, to, subject, date, labels, body}`
- **Gmail send/reply**: `{status: "sent", id, threadId}`
- **Calendar list**: `[{id, summary, start, end, location, description, htmlLink}]`
- **Calendar create**: `{status: "created", id, summary, htmlLink}`
- **Drive search**: `[{id, name, mimeType, modifiedTime, webViewLink}]`
- **Drive get**: `{id, name, mimeType, modifiedTime, size, webViewLink, parents, owners}`
- **Drive upload**: `{status: "uploaded", id, name, mimeType, webViewLink}`
- **Drive download**: `{status: "downloaded", id, name, path, mimeType}`
- **Drive create-folder**: `{status: "created", id, name, webViewLink}`
- **Drive share**: `{status: "shared", permissionId, fileId, role, type}`
- **Drive delete**: `{status: "trashed" | "deleted", fileId, permanent}`
- **Contacts list**: `[{name, emails: [...], phones: [...]}]`
- **Sheets get**: `[[cell, cell, ...], ...]`
- **Sheets create**: `{status: "created", spreadsheetId, title, spreadsheetUrl}`
- **Docs create**: `{status: "created", documentId, title, url}`
- **Docs append**: `{status: "appended", documentId, inserted_at, characters}`

## Rules

1. **Never send email, create/delete calendar events, delete Drive files, share files, or modify Docs/Sheets without confirming with the user first.** Show what will be done (recipients, file IDs, content, share role) and ask for approval. For `drive delete`, prefer the default trash (reversible) over `--permanent`. — **Plus the 2026-06-12 verification rule:** after a write, if the operation involved attachments, Meet links, recurrence, or any other feature in the audit-known-gaps list, follow up with a read (`gmail get`, `events.get`) to confirm the artifact actually contains what you told the user. A `status: sent` or `status: created` from the API is NOT sufficient evidence.
2. **Check auth before first use** — run `setup.py --check`. If it fails, guide the user through setup.
3. **Use the Gmail search syntax reference** for complex queries — load it with `skill_view("google-workspace", file_path="references/gmail-search-syntax.md")`.
4. **Calendar times must include timezone** — always use ISO 8601 with offset (e.g., `2026-03-01T10:00:00-06:00`) or UTC (`Z`).
5. **Respect rate limits** — avoid rapid-fire sequential API calls. Batch reads when possible.
6. **Hard rule on capability gaps:** for the operations listed in "CRITICAL CAPABILITY GAPS" above (gmail send/reply with attachments, calendar create with Meet, calendar list with recurrence), NEVER call the bare `gmail send` / `calendar create` from `google_api.py`. Use the bundled helpers in `scripts/` (or call the raw Gmail/Calendar API directly). Sending a message whose body claims attachments that weren't sent is a hard error against the user — re-read the 2026-06-12 incident in `references/known-gaps-audit-2026-06-12.md` if in doubt.
7. **Hard rule on post-patch validation:** when a patch touches `google_api.py` (Fase 2 / Fase 3 type changes), do NOT merge the patch into production based on `pytest X/X` alone. The 40/40 pytest pass on Fase 2 missed a real-API 400 (`singleEvents=False` + `orderBy=startTime`) that the mock didn't validate. After the test suite is green, run at least one **Nivel 1 manual smoke** against the real account: invoke the new/changed command with realistic args, confirm the real API returns 200 + the expected artifact (e.g. for `calendar list`, both default and `--single-events` paths). Only then can the patch be promoted from workspace to production.

**Hard rule on send-with-attachments recipe (2026-06-22, Carla Aguilera incident):** the canonical helper `scripts/send_email_attachments.py` accepts `--body` (string) and `--attachments` (comma-separated paths), NOT `--body-file` nor repeated `--attachment`. The companion helper `scripts/send_email_with_attachments.py` (under `asistente-personal-workspace`) accepts `--body-file` and repeated `--attachment`, but as of 2026-06-22 had a syntax error from the OAuth token template masking. Recipe for emails with attachments: (1) download file locally with `$GAPI drive download <id> --output /tmp/<name>`, (2) `python3 scripts/send_email_attachments.py --to X --from-header "Y <...>" --subject "..." --body "..." --attachments "/tmp/<name>"`, (3) verify with `gmail get <id>` and if the wrapper doesn't expose `parts[].filename`, fall back to a raw API walk (see `scripts/verify_attachments.py` reference below). NEVER trust a green "OK id=..." response without the post-send attachment check — recipient WILL receive an email with no attachment and the body WILL lie about it.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `NOT_AUTHENTICATED` | Run setup Steps 2-5 above |
| `REFRESH_FAILED` | Token revoked or expired — redo Steps 3-5 |
| `HttpError 403: Insufficient Permission` | Missing API scope — `$GSETUP --revoke` then redo Steps 3-5 |
| `AUTHENTICATED (partial)` or "Token missing scopes" | New write capabilities (Drive write/delete, Docs create/edit) require re-authorization. `$GSETUP --revoke` then redo Steps 3-5 to grant the upgraded scopes. |
| `HttpError 403: Access Not Configured` | API not enabled — user needs to enable it in Google Cloud Console |
| `ModuleNotFoundError` | Run `$GSETUP --install-deps` |
| Advanced Protection blocks auth | Workspace admin must allowlist the OAuth client ID |

## Revoking Access

```bash
$GSETUP --revoke
```
