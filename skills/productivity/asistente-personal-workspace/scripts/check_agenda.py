#!/usr/bin/env python3
"""
R9 — Verificación de agenda antes de crear evento Calendar.

Uso:
    python3 check_agenda.py <fecha_iso> <hora_inicio> <duracion_min> [tz_offset]

Ejemplo:
    python3 check_agenda.py 2026-06-08 15:00 60 -04:00

Salida:
    - Lista de eventos existentes en la franja solicitada
    - Detección de conflictos
    - Sugerencias de horarios alternativos

Dependencias:
    - google-api-python-client
    - Token OAuth en ~/.hermes/google_token.json
"""

import sys
import json
import os
import datetime as dt
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def load_creds():
    with open(os.path.expanduser("~/.hermes/google_token.json")) as f:
        token = json.load(f)
    with open(os.path.expanduser("~/.hermes/google_client_secret.json")) as f:
        cs = json.load(f)
    return Credentials(
        token=token.get("access_token") or token.get("token"),
        refresh_token=token.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cs.get("installed", {}).get("client_id") or cs.get("client_id"),
        client_secret=cs.get("installed", {}).get("client_secret") or cs.get("client_secret"),
        scopes=token.get("scope", "").split(),
    )


def parse_fecha(fecha_str, hora_str, tz_offset):
    """Parsea YYYY-MM-DD HH:MM + offset a datetime timezone-aware."""
    try:
        hora = dt.datetime.strptime(hora_str, "%H:%M").time()
    except ValueError:
        print(f"ERROR: hora '{hora_str}' no es HH:MM válido")
        sys.exit(1)
    try:
        fecha = dt.datetime.strptime(fecha_str, "%Y-%m-%d").date()
    except ValueError:
        print(f"ERROR: fecha '{fecha_str}' no es YYYY-MM-DD válido")
        sys.exit(1)
    naive = dt.datetime.combine(fecha, hora)
    return naive.replace(tzinfo=dt.timezone(dt.timedelta(hours=int(tz_offset[:3]))))


def listar_eventos_del_dia(cal, fecha_inicio, fecha_fin):
    """Lista todos los eventos entre fecha_inicio y fecha_fin."""
    result = cal.events().list(
        calendarId="primary",
        timeMin=fecha_inicio.isoformat(),
        timeMax=fecha_fin.isoformat(),
        singleEvents=True,
        orderBy="startTime",
    ).execute()
    return result.get("items", [])


def detectar_conflictos(eventos, inicio_solicitado, fin_solicitado):
    """Retorna lista de eventos que se solapan con el horario solicitado."""
    conflictos = []
    for ev in eventos:
        ev_start = ev["start"].get("dateTime", ev["start"].get("date"))
        ev_end = ev["end"].get("dateTime", ev["end"].get("date"))
        # Convertir a datetime
        ev_start_dt = dt.datetime.fromisoformat(ev_start.replace("Z", "+00:00"))
        ev_end_dt = dt.datetime.fromisoformat(ev_end.replace("Z", "+00:00"))
        if ev_start_dt < fin_solicitado and ev_end_dt > inicio_solicitado:
            conflictos.append({
                "id": ev["id"],
                "titulo": ev.get("summary", "(sin título)"),
                "inicio": ev_start_dt,
                "fin": ev_end_dt,
            })
    return conflictos


def sugerir_alternativas(cal, fecha, hora_inicio, duracion_min, conflictos):
    """Sugiere 3 huecos libres en el mismo día."""
    # Buscar huecos de 8 AM a 8 PM hora local
    dia_inicio = dt.datetime.combine(fecha, dt.time(8, 0))
    dia_fin = dt.datetime.combine(fecha, dt.time(20, 0))
    eventos = listar_eventos_del_dia(cal, dia_inicio, dia_fin)

    huecos = []
    cursor = dia_inicio
    duracion = dt.timedelta(minutes=duracion_min)

    for ev in eventos:
        ev_start_str = ev["start"].get("dateTime", ev["start"].get("date"))
        ev_end_str = ev["end"].get("dateTime", ev["end"].get("date"))
        ev_start = dt.datetime.fromisoformat(ev_start_str.replace("Z", "+00:00"))
        ev_end = dt.datetime.fromisoformat(ev_end_str.replace("Z", "+00:00"))

        if ev_start - cursor >= duracion:
            huecos.append((cursor, ev_start))
        cursor = max(cursor, ev_end)

    if dia_fin - cursor >= duracion:
        huecos.append((cursor, dia_fin))

    return huecos[:3]


def main():
    if len(sys.argv) < 4:
        print("Uso: python3 check_agenda.py <YYYY-MM-DD> <HH:MM> <duracion_min> [tz_offset]")
        print("Ejemplo: python3 check_agenda.py 2026-06-08 15:00 60 -04:00")
        sys.exit(1)

    fecha_str = sys.argv[1]
    hora_str = sys.argv[2]
    duracion = int(sys.argv[3])
    tz_offset = sys.argv[4] if len(sys.argv) > 4 else "-04:00"

    inicio = parse_fecha(fecha_str, hora_str, tz_offset)
    fin = inicio + dt.timedelta(minutes=duracion)

    # Margen de 1 hora antes y después para detectar eventos adyacentes
    margen_inicio = inicio - dt.timedelta(hours=1)
    margen_fin = fin + dt.timedelta(hours=1)

    print(f"📅 Verificando agenda para {fecha_str} {hora_str} ({duracion} min)")
    print(f"   Rango: {inicio.strftime('%H:%M')} - {fin.strftime('%H:%M')} (TZ {tz_offset})")
    print()

    creds = load_creds()
    cal = build("calendar", "v3", credentials=creds)
    eventos = listar_eventos_del_dia(cal, margen_inicio, margen_fin)

    if not eventos:
        print("✅ Día libre. No hay eventos en la franja.")
        return

    print(f"📋 Eventos en la franja (±1h):\n")
    for ev in eventos:
        ev_start_str = ev["start"].get("dateTime", ev["start"].get("date"))
        ev_end_str = ev["end"].get("dateTime", ev["end"].get("date"))
        ev_start = dt.datetime.fromisoformat(ev_start_str.replace("Z", "+00:00"))
        ev_end = dt.datetime.fromisoformat(ev_end_str.replace("Z", "+00:00"))
        titulo = ev.get("summary", "(sin título)")
        print(f"  • {ev_start.strftime('%H:%M')}-{ev_end.strftime('%H:%M')}  {titulo}")

    conflictos = detectar_conflictos(eventos, inicio, fin)
    print()

    if conflictos:
        print(f"🔴 CONFLICTO DETECTADO ({len(conflictos)} evento(s)):\n")
        for c in conflictos:
            print(f"  • {c['inicio'].strftime('%H:%M')}-{c['fin'].strftime('%H:%M')}  {c['titulo']}")

        print(f"\n💡 Sugerencias de horarios alternativos:\n")
        fecha_date = dt.datetime.strptime(fecha_str, "%Y-%m-%d").date()
        sugerencias = sugerir_alternativas(cal, fecha_date, hora_str, duracion, conflictos)
        if sugerencias:
            for s_inicio, s_fin in sugerencias:
                print(f"  • {s_inicio.strftime('%H:%M')}-{s_fin.strftime('%H:%M')}")
        else:
            print("  (No hay huecos suficientes en el día)")
    else:
        print("✅ SIN CONFLICTOS. El horario está libre.")


if __name__ == "__main__":
    main()
