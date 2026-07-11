#!/usr/bin/env python3
"""Crea un evento de Google Calendar con Google Meet embebido en una sola llamada.

Por qué existe: la skill `google-workspace` (google_api.py) tiene `calendar create`
que NO genera Google Meet automáticamente — el evento se crea sin `conferenceData`
aunque el cuerpo del email diga "te agendo el link por calendario". Si la cita es
virtual, el evento Calendar DEBE incluir Meet desde el `insert` mismo (no crear
primero y patchear después — el attendee recibe la invitación pelada).

Este script usa Calendar API directa con `conferenceData.createRequest` para
generar el Meet embebido en la misma llamada API. Después de crear, verifica que
`hangoutLink` y `conferenceData.entryPoints` están presentes.

R13 — Meet verificable.

Uso (crear):
    python3 calendar_create_with_meet.py \\
        --summary "Reunión con Antonio" \\
        --start "2026-06-15T10:00:00-04:00" \\
        --end "2026-06-15T10:30:00-04:00" \\
        --attendees "antonio@ejemplo.com" \\
        --description "Temas: Q2 review, roadmap"

Uso (patch — añadir Meet a evento existente):
    python3 calendar_create_with_meet.py \\
        --patch EVENT_ID

Opciones adicionales:
    --location "Oficina 3B" \\
    --timezone "America/Caracas"               # default
    --token ~/.hermes/google_token.json         # default
    --send-updates all                          # notificar a attendees

Requisitos:
- Token OAuth en ~/.hermes/google_token.json con scope calendar y calendar.events
- pip install google-auth google-auth-oauthlib google-api-python-client
"""

import os
import sys
import argparse

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.events",
]
DEFAULT_TOKEN=os.path.expanduser("~/.hermes/google_token.json")
DEFAULT_TZ = "America/Caracas"


def get_service(token_path):
    """Construye el servicio Calendar v3 autenticado con OAuth."""
    if not os.path.exists(token_path):
        print(f"ERROR: token OAuth no encontrado en {token_path}", file=sys.stderr)
        sys.exit(2)
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def build_conference_request():
    """Retorna el dict `conferenceData` con createRequest para Google Meet."""
    return {
        "createRequest": {
            "requestId": "hermes-meet",
            "conferenceSolutionKey": {"type": "hangoutsMeet"},
        }
    }


def verify_meet(event, label=""):
    """Verifica que el evento tenga hangoutLink y conferenceData.entryPoints.

    Si falta alguno, imprime error y sale con código 2.
    """
    prefix = f"[{label}] " if label else ""
    hangout = event.get("hangoutLink")
    conference = event.get("conferenceData", {})
    entry_points = conference.get("entryPoints", [])

    if not hangout:
        print(
            f"ERROR: {prefix}hangoutLink ausente — Meet NO se generó",
            file=sys.stderr,
        )
        sys.exit(3)
    if not entry_points:
        print(
            f"ERROR: {prefix}conferenceData.entryPoints vacío — Meet NO se generó",
            file=sys.stderr,
        )
        sys.exit(3)

    # Verificar que hay al menos un entryPoint de tipo video
    video_eps = [ep for ep in entry_points if ep.get("entryPointType") == "video"]
    if not video_eps:
        print(
            f"ERROR: {prefix}sin entryPoint tipo 'video' en conferenceData",
            file=sys.stderr,
        )
        sys.exit(3)

    return True


def create_event(service, *, summary, start_dt, end_dt, description="",
                 location="", attendees=None, timezone=DEFAULT_TZ,
                 send_updates="none"):
    """Crea un evento Calendar con Google Meet embebido.

    Usa conferenceDataVersion=1 para que la API devuelva el conferenceData
    completo en la respuesta del insert (necesario para verificar el Meet).
    """
    event_body = {
        "summary": summary,
        "start": {
            "dateTime": start_dt,
            "timeZone": timezone,
        },
        "end": {
            "dateTime": end_dt,
            "timeZone": timezone,
        },
        "conferenceData": build_conference_request(),
    }
    if description:
        event_body["description"] = description
    if location:
        event_body["location"] = location
    if attendees:
        event_body["attendees"] = [
            {"email": a.strip()} for a in attendees.split(",") if a.strip()
        ]

    result = (
        service.events()
        .insert(
            calendarId="primary",
            body=event_body,
            conferenceDataVersion=1,
            sendUpdates=send_updates,
        )
        .execute()
    )
    verify_meet(result, label="create")
    return result


def patch_event_with_meet(service, event_id, send_updates="none"):
    """Añade Google Meet a un evento ya existente.

    Obtiene el evento actual, le añade conferenceData.createRequest,
    y hace PATCH con conferenceDataVersion=1.
    """
    # Obtener el evento actual para no perder datos
    existing = service.events().get(
        calendarId="primary", eventId=event_id
    ).execute()

    # Añadir conferenceData
    existing["conferenceData"] = build_conference_request()

    result = (
        service.events()
        .patch(
            calendarId="primary",
            eventId=event_id,
            body=existing,
            conferenceDataVersion=1,
            sendUpdates=send_updates,
        )
        .execute()
    )
    verify_meet(result, label="patch")
    return result


def format_output(result):
    """Imprime el resultado en formato legible y parseable."""
    hangout = result.get("hangoutLink", "N/A")
    summary = result.get("summary", "(sin título)")
    event_id = result.get("id", "N/A")
    start = result.get("start", {}).get("dateTime", "N/A")

    print(f"id={event_id}")
    print(f"summary={summary}")
    print(f"start={start}")
    print(f"hangoutLink={hangout}")
    print(f"htmlLink={result.get('htmlLink', 'N/A')}")

    # Entry points para debug
    eps = result.get("conferenceData", {}).get("entryPoints", [])
    for ep in eps:
        etype = ep.get("entryPointType", "?")
        uri = ep.get("uri", "")
        label = ep.get("label", "")
        print(f"entryPoint[{etype}] uri={uri} label={label}")


def main():
    p = argparse.ArgumentParser(
        description="Crea evento Calendar con Google Meet embebido (R13)."
    )
    # Modo crear
    p.add_argument("--summary", help="Título del evento (requerido en modo crear)")
    p.add_argument(
        "--start",
        help="Fecha/hora inicio ISO 8601 con TZ (ej: 2026-06-15T10:00:00-04:00)",
    )
    p.add_argument("--end", help="Fecha/hora fin ISO 8601 con TZ")
    p.add_argument("--description", default="", help="Descripción del evento")
    p.add_argument("--location", default="", help="Ubicación")
    p.add_argument(
        "--attendees",
        default="",
        help="Emails separados por coma (ej: a@x.com,b@x.com)",
    )
    p.add_argument(
        "--send-updates",
        default="none",
        choices=["all", "externalOnly", "none"],
        help="Notificar a attendees (default: none)",
    )

    # Modo patch
    p.add_argument(
        "--patch",
        metavar="EVENT_ID",
        help="Añadir Meet a un evento existente (modo patch)",
    )

    # Comunes
    p.add_argument(
        "--timezone",
        default=DEFAULT_TZ,
        help=f"Zona horaria (default: {DEFAULT_TZ})",
    )
    p.add_argument("--token", default=DEFAULT_TOKEN, help="Ruta al token OAuth")

    args = p.parse_args()

    # Validar modo
    if args.patch:
        # Modo patch — solo necesita event_id
        service = get_service(args.token)
        result = patch_event_with_meet(
            service, args.patch, send_updates=args.send_updates
        )
        format_output(result)
        return

    # Modo crear — requiere summary, start, end
    if not args.summary or not args.start or not args.end:
        print(
            "ERROR: --summary, --start, --end son obligatorios en modo crear.",
            file=sys.stderr,
        )
        print(
            "       Usa --patch EVENT_ID para añadir Meet a evento existente.",
            file=sys.stderr,
        )
        sys.exit(2)

    service = get_service(args.token)
    result = create_event(
        service,
        summary=args.summary,
        start_dt=args.start,
        end_dt=args.end,
        description=args.description,
        location=args.location,
        attendees=args.attendees,
        timezone=args.timezone,
        send_updates=args.send_updates,
    )
    format_output(result)


if __name__ == "__main__":
    main()
