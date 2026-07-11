# Known Gaps: google_api.py vs Google Workspace API Spec

**Audit date:** 2026-06-12
**Audited file:** `~/.hermes/skills/productivity/google-workspace/scripts/google_api.py` (1225 lines, 24 commands)
**Audited by:** researcher profile (Hermes Kanban task `t_2c4114de`)
**Trigger incident:** 2026-06-12, agent sent email to Antonio whose body said "Adjunto los 3 archivos" but `gmail send` was called without `--attachments` (no such flag in argparse) and no files were attached. User was explicit: *"No debiste enviar el correo si no se podían adjuntar los archivos."*

**Read this file before:** sending any email whose body references attachments; creating any Calendar event that should include Meet; listing events that may be recurring; or any operation that touches a feature you have not personally verified end-to-end.

---

## 1. Summary

| Severity | Count | Examples |
|----------|-------|----------|
| CRITICAL | 3 | gmail send without attachments; calendar create without Meet; gmail reply without attachments |
| HIGH     | 7 | calendar list destroys recurrence; calendar get/update/patch missing; gmail delete missing; drive list missing; calendar recurrence missing; gmail drafts/threads missing |
| MEDIUM/LOW | 8 | pagination everywhere; missing bcc; missing reminders; sheets batchUpdate; docs formatting; etc. |
| **Total** | **18** | |

Coverage of the official Google Workspace API surface: ~35%.

---

## 2. Critical gaps (block real use)

### Gap #1 — `gmail send` cannot send attachments
- **File:** `gmail_send()` lines 318-357
- **Argparse:** lines 1071-1079 (no `--attachments`)
- **Root cause:** uses `email.mime.text.MIMEText` (single-part). Spec requires `MIMEMultipart` + `MIMEBase` + base64 per file.
- **Workaround (verified 2026-06-12):** `scripts/send_email_attachments.py` in this skill.
- **Spec:** https://developers.google.com/workspace/gmail/api/guides/sending#creating_messages_with_attachments

### Gap #2 — `calendar create` does not generate Google Meet
- **File:** `calendar_create()` lines 518-552
- **Argparse:** lines 1107-1115 (no `--conference-data`)
- **Root cause:** never sets `conferenceData` and never passes `conferenceDataVersion=1` to `events().insert()`.
- **Workaround (verified 2026-06-12):** create event first, then PATCH with `conferenceData.createRequest` (recipe below).
- **Spec:** https://developers.google.com/calendar/api/v3/reference/events/insert
- **Pitfall:** Google Meet is only generated for events on a Google Workspace calendar. On a personal `@gmail.com` calendar the API accepts the request but `hangoutLink` may remain null. Warn the user when relevant.

**Patch-after-create recipe (copy-paste safe):**
```python
event_patch = {
    "conferenceData": {
        "createRequest": {
            "requestId": f"meet-{event_id}-{timestamp}",
            "conferenceSolutionKey": {"type": "eventHangout"}
        }
    }
}
service.events().patch(
    calendarId="primary",
    eventId=event_id,
    body=event_patch,
    conferenceDataVersion=1
).execute()
```

### Gap #3 — `gmail reply` cannot send attachments
- Same root cause as #1 but in `gmail_reply()` lines 361-420. Same workaround applies.

---

## 3. High gaps (will bite in real use)

| Command | Gap | Impact |
|---------|-----|--------|
| `calendar list` | `singleEvents=True` hardcoded (line 477) | Recurring events flattened, `recurrence` lost |
| `calendar get`   | subcommand missing | Can't inspect a created event |
| `calendar update/patch` | subcommands missing | Can't modify a created event |
| `calendar create --recurrence` | flag missing | Can't create RRULE series |
| `gmail delete` | subcommand missing | Can't trash/delete messages |
| `gmail drafts` | subcommands missing | Can't use drafts |
| `gmail threads` | subcommands missing | Can't operate on threads |
| `drive list` | subcommand missing | Can't list folder contents without a search query |

---

## 4. Multi-phase patching pattern (validated 2026-06-12)

This is the pattern that worked. Use it again when auditing any other skill.

### Phase 1 — Audit (researcher profile, V4-Pro, effort=xhigh, thinking on)
- Read the entire target file
- Compare against the official spec of the underlying API
- Produce a single AUDIT.md with: executive summary, per-command gap table, top-5 critical findings, recommended Phase 2 scope
- Do NOT modify the target file. Inventory only.

### Phase 2 — Patch (code-builder profile, V4-Pro) → review (code-reviewer profile, eslabón T(N-0.5) obligatorio)
- Backup target file with timestamp suffix FIRST
- Implement the MUST-FIX + SHOULD-FIX items from the audit
- Validate with `py_compile.compile(doraise=True)`
- Run smoke tests on every changed command (parse `python3 ... --help` and confirm new flags exist)
- Code-reviewer verifies: backward compatibility, structural correctness of the fix, security, docstrings
- If reviewer BLOCKED, code-builder re-runs. If APPROVED, advance to Phase 3.

### Phase 3 — Tests (test-writer, V4-Flash) + Phase 4 — QA (qa, V4-Flash)
- test-writer: pytest suite covering happy path + 6+ edge cases per command. Mocks for `googleapiclient.discovery.build`, never touches the real account.
- qa: run pytest, then run a smoke-test against a disposable mailbox (`qa-tmsve@gmail.com` or equivalent). Report pass/fail with recommendation GO/NO-GO.

### Why the eslabón (T2.5) is mandatory
On 2026-06-11 in a separate Quiniela project, T2 (frontend) was forced to `done` without review, because there was no T2.5 between code-builder and test-writer. 39 minutes of human review were needed to fix what the reviewer would have caught. The rule: T2 → T2.5 → T3 → T4. Never collapse T2.5.

### Why multi-phase with user approval between phases
User said: *"como un cohete 🚀 que lanza la NASA por partes"*. The user wants to approve each phase. Don't queue all phases at once expecting the user to rubber-stamp them.

---

## 5. The hard rule (from the 2026-06-12 incident)

> The user was explicit: **"No debiste enviar el correo si no se podían adjuntar los archivos."**

Encode this as: **for any message whose body references attachments, files, "adjunto", "attached", or "se adjunta" — STOP and use `scripts/send_email_attachments.py`. Do not call the bare `gmail send` from `google_api.py`.**

The same rule generalizes: **for any event whose purpose implies a video link — STOP and use the Meet workaround. Do not call the bare `calendar create` from `google_api.py` and assume Meet will appear.**

The same rule generalizes further: **for any operation that touches a feature you have not personally end-to-end verified, do not assume the bundled CLI implements it. Verify with `python3 ... --help` and (for write operations) a follow-up read.**

---

## 6. Status (Fase 2 closed 2026-06-12, Fase 3A pending)

| Task | ID | Assignee | Status |
|------|----|---------|--------|
| Audit | `t_2c4114de` | researcher | ✅ done |
| Patch | `t_520200a7` | code-builder | ✅ done — 9 gaps parcheados, instalado en producción |
| Review | `t_89aa35a6` | code-reviewer | ✅ done — APPROVED 8/10, 2 obs. menores |
| Tests | `t_472dc122` | test-writer | ✅ done — 40/40 pytest pass |
| Stress tests | `t_f735b176` | test-writer | 🟡 running (Fase 3A, 2026-06-12) |
| Minor fixes | `t_d23f3583` | code-builder | 📦 archived (Opción A) |
| QA real | `t_2c39a240` | qa | ✅ done (GO on 40/40 tests, no real smoke) |

**Fase 2 closed:** 9 gaps (1-9) shipped to production. Backups at `~/.hermes/skills/productivity/google-workspace/scripts/google_api.py.bak-pre-F2-20260612-190428` and `.bak-pre-F2-final-20260612-195239`.

**Deuda técnica documentada para Fase 3A:**
- Validación RRULE client-side (Check 7 del code-reviewer)
- Docstrings en `gmail_send`, `gmail_reply`, `calendar_list`, `calendar_create` (Check 10)

---

## 7. NEW: post-Fase-2 Nivel 1 validation bug (found 2026-06-12 ~20:00 VE)

After the Fase 2 patch was installed in production, a manual smoke test of `calendar list` (with the new default `singleEvents=False`) failed:

```
googleapiclient.errors.HttpError: <HttpError 400 when requesting
https://www.googleapis.com/calendar/v3/calendars/primary/events?...
&singleEvents=false&orderBy=startTime
returned "The requested ordering is not available for the particular query.">
```

**Root cause:** the patch changed `singleEvents` from hardcoded `True` to a flag (`args.single_events`), but kept `orderBy="startTime"` unconditional. Google Calendar API rejects `orderBy=startTime` when `singleEvents=False` because recurring events share a single `start` (first occurrence), so sorting by start time is undefined.

**Fix (applied 2026-06-12):** in both gws and Python-client branches, only add `orderBy="startTime"` when `args.single_events` is True. gws: `**({"orderBy": "startTime"} if args.single_events else {})`. Python-client: build `params` dict and conditional insert.

**Why the test suite (40/40 pytest) didn't catch it:** tests use `monkeypatch.setattr` mocks for `service.events().list()`. Mocks don't enforce real API parameter compatibility. Tests pass with mutually-incompatible parameters because the mock doesn't validate.

**The lesson (FIRST-CLASS, encode in SKILL.md):**
> **Mocks ≠ reality.** A 40/40 pytest pass on a Google-Workspace-style skill is necessary but not sufficient evidence that the production behavior matches the spec. Before declaring GO, run at least one Nivel 1 manual validation per new feature against the real Google account, even if the test suite is green. Specifically for `calendar list`, test BOTH the default (`singleEvents=False`, no `orderBy`) AND the override (`--single-events`, with `orderBy=startTime`).

**The orchestrator's blind spot:** the code-reviewer of Fase 2 (an agent) approved the patch with 8/10 checks. The `orderBy`+`singleEvents` incompatibility was not in its checklist. The fix only surfaced when a human (or a subagent playing a human role) executed the command end-to-end. **For any new feature that interacts with an external API, the verification step must include at least one real-API invocation**, not just a unit test on a mock.

---

## 8. NEW: skill usage stats (Fase 2 + Nivel 1, 2026-06-12)

| Command | Times used in session | Real-API result |
|---------|-----------------------|------------------|
| `gmail send` (bare) | 1 | ✅ body sent |
| `gmail send` via `send_email_attachments.py` | 2 | ✅ 3 adjuntos en cada uno (Antonio + Amada) |
| `gmail reply` (with `--attachments`) | 1 (Nivel 1 test) | ✅ 1 adjunto, thread correcto |
| `gmail delete` (trash) | 1 (Nivel 1 test) | ✅ reversible, verificado en papelera |
| `calendar create --conference-data` | 4 | ✅ hangoutLink en cada uno |
| `calendar create` (no Meet) | 5 | ✅ |
| `calendar list` (default, post-patch) | 1 (Nivel 1 test) | ❌ initial 400 → ✅ after fix |
| `drive download` (smoke para adjuntos) | 6 | ✅ |

**Conclusión:** Fase 2 patcheó los 9 huecos correctamente **excepto** la incompatibilidad `orderBy`+`singleEvents` que solo se descubrió en Nivel 1. Confirma: tests verdes ≠ GO real.
