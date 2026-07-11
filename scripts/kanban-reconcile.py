#!/usr/bin/env python3
"""
kanban-reconcile.py — Reconcilia el inventario Kanban.

Mueve todas las tarjetas en status 'archived' que tengan completed_at
anterior al inicio del sprint actual a status 'done' con
result='out-of-sprint-archived'.

Esto limpia el inventario: las cards archived de sprints pasados quedan
marcadas como 'done' para que no ensucien queries de estado ni simulen
trabajo pendiente.

Uso:
    python3 kanban-reconcile.py              # dry-run (report only)
    python3 kanban-reconcile.py --apply      # aplicar cambios
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone

KANBAN_DB = os.path.expanduser("~/.hermes/kanban.db")
ACTIVE_PLAN = os.path.expanduser("~/.hermes/state/active_plan.json")

# Resultado estático asignado a cada card reconciliada.
RESULT_TAG = "out-of-sprint-archived"


def load_sprint_start():
    """
    Determina el timestamp (unix epoch) del inicio del sprint actual.

    Estrategia:
    1. Leer active_plan.json y buscar la fase con status 'in_progress'
       o la última fase completada con sprint recente.
    2. Si hay múltiples phases 'in_progress', tomar la mas reciente.
    3. Fallback: si no se puede leer active_plan.json, usar el timestamp
       de creación de la card más reciente en status 'running' o 'ready'.
    """
    sprint_start = None

    # --- Estrategia 1: active_plan.json ---
    try:
        with open(ACTIVE_PLAN, "r") as f:
            plan = json.load(f)

        phases = plan.get("phases", [])
        candidates = []
        for phase in phases:
            status = phase.get("status", "")
            started = phase.get("started_at") or phase.get("completed_at")
            if status in ("in_progress", "ready"):
                candidates.append((status, started, phase.get("id", "?")))
            elif status == "done" and started:
                candidates.append((status, started, phase.get("id", "?")))

        # Preferir 'in_progress' si existe
        in_progress = [c for c in candidates if c[0] == "in_progress"]
        if in_progress:
            # Tomar el más reciente
            in_progress.sort(key=lambda x: x[1] or "", reverse=True)
            sprint_start_str = in_progress[0][1]
            sprint_start = _parse_iso(sprint_start_str)
        elif candidates:
            # Sino, tomar la fase done más reciente
            candidates.sort(key=lambda x: x[1] or "", reverse=True)
            sprint_start_str = candidates[0][1]
            sprint_start = _parse_iso(sprint_start_str)
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        pass

    # --- Estrategia 2: fallback a DB ---
    if sprint_start is None:
        conn = sqlite3.connect(KANBAN_DB)
        row = conn.execute(
            "SELECT MIN(created_at) FROM tasks "
            "WHERE status IN ('running','ready') AND created_at IS NOT NULL"
        ).fetchone()
        conn.close()
        if row and row[0]:
            sprint_start = row[0]

    return sprint_start


def _parse_iso(iso_str):
    """Parsea un ISO date string (YYYY-MM-DD o YYYY-MM-DDTHH:MM:SS) a epoch."""
    if not iso_str or not isinstance(iso_str, str):
        return None
    iso_str = iso_str.strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(iso_str, fmt)
            return int(dt.replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    return None


def reconcile(dry_run=True):
    """
    Ejecuta la reconciliación.

    Retorna un dict con estadísticas.
    """
    conn = sqlite3.connect(KANBAN_DB)
    conn.row_factory = sqlite3.Row

    sprint_start = load_sprint_start()
    if sprint_start is None:
        print("ERROR: No se pudo determinar el inicio del sprint actual.")
        print("       Ni active_plan.json ni la DB proporcionaron un timestamp.")
        conn.close()
        return {"error": "no-sprint-start"}

    sprint_dt = datetime.fromtimestamp(sprint_start, tz=timezone.utc)
    print(f"Sprint actual iniciado: {sprint_dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"Timestamp (epoch): {sprint_start}")
    print()

    # Seleccionar cards a reconciliar:
    # - status='archived'
    # - completed_at IS NULL  (nunca se completaron formalmente, pero fueron archived)
    #   OR completed_at < sprint_start
    rows = conn.execute(
        "SELECT id, title, status, completed_at, created_at, result "
        "FROM tasks "
        "WHERE status='archived' AND ("
        "  completed_at IS NULL OR completed_at < ?"
        ")",
        (sprint_start,),
    ).fetchall()

    print(f"Cards a reconciliar: {len(rows)}")
    print("-" * 70)

    moved = 0
    skipped = 0
    for row in rows:
        comp_str = (
            datetime.fromtimestamp(row["completed_at"], tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M"
            )
            if row["completed_at"]
            else "NULL"
        )
        title = (row["title"] or "")[:55]
        print(f"  {row['id']}  completed={comp_str}  {title}")

        if dry_run:
            moved += 1
            continue

        # Aplicar el cambio
        try:
            conn.execute(
                "UPDATE tasks SET status='done', result=? WHERE id=?",
                (RESULT_TAG, row["id"]),
            )
            moved += 1
        except sqlite3.Error as e:
            print(f"    ERROR: {e}")
            skipped += 1

    if not dry_run:
        conn.commit()

    conn.close()

    print("-" * 70)
    print(f"Total: {moved} movidas a 'done' (result='{RESULT_TAG}')")
    if skipped:
        print(f"       {skipped} saltadas por error")
    if dry_run:
        print()
    print("MODO DRY-RUN" if dry_run else "MODO APLICADO")
    return {
        "sprint_start": sprint_start,
        "sprint_start_iso": sprint_dt.isoformat(),
        "total_archived_before": len(rows),
        "moved": moved,
        "skipped": skipped,
        "dry_run": dry_run,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Reconcilia el inventario Kanban: archived→done para cards pre-sprint."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Aplicar cambios (default: dry-run, solo reportar).",
    )
    args = parser.parse_args()

    print("=" * 70)
    print("kanban-reconcile.py — Reconciliación de Inventario Kanban")
    print("=" * 70)
    print()

    result = reconcile(dry_run=not args.apply)

    print()
    print("RESULTADO:")
    print(json.dumps(result, indent=2, default=str))

    if result.get("error"):
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
