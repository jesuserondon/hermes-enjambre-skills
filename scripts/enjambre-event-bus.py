#!/usr/bin/env python3
"""
enjambre-event-bus.sh
=====================

Watcher que conecta el sistema de eventos Kanban (`task_events`) con los 4
handlers idempotentes creados en ~/.hermes/handlers/.

Eventos a disparar:
  - on_sprint_closed      ← cuando un task entra a status='done' Y su
                            context.tenant está en `sprints_tracked`
  - on_card_stuck         ← cuando kind='blocked' (consecutive_failures
                            de la task >= 2) o kind='gave_up'
  - on_dispatcher_idle    ← cuando el último evento 'completed'/'spawned'/
                            'blocked'/'gave_up'/'crashed' tiene >2h
                            sin ningún evento nuevo
  - on_memory_pressure    ← cuando el archivo de tamaño del kanban.db
                            supera MB_HIGH_WM, o cuando el último
                            evento 'memory_pressure' tiene >6h

Idempotencia: cada `event_id` se procesa UNA sola vez por proceso; al
arrancar, el script carga el último `id` ya visto desde
~/.hermes/state/event-bus-seen-id.

Salida: stdout con un JSON por evento procesado (info). Exit 0 siempre
(mata el antipatrón "falla silenciosa"); un handler que falle se
registra en stderr pero no detiene el bus.

Uso:
  python3 ~/.hermes/scripts/enjambre-event-bus.py tick    # procesa
                                                            # pendientes
                                                            # y sale
  python3 ~/.hermes/scripts/enjambre-event-bus.py watch    # loop
                                                            # infinito
                                                            # (60s)
"""
from __future__ import annotations
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

# FIX-CRIT-03: Hardcode global paths. HERMES_HOME resolves to the active
# profile dir (e.g. ~/.hermes/profiles/code-reviewer/) when run from a
# profile session, which points to empty/missing kanban.db, handlers/,
# and state/. Always use the global ~/.hermes/ paths so the event-bus
# sees the real DB, real handlers, and real state regardless of caller.
HERMES_HOME = Path("/home/mentoria/.hermes")
KANBAN_DB = HERMES_HOME / "kanban.db"
HANDLERS_DIR = HERMES_HOME / "handlers"
STATE_DIR = HERMES_HOME / "state"
SEEN_ID_FILE = STATE_DIR / "event-bus-seen-id"
LOG_FILE = STATE_DIR / "event-bus.log"

TZ_VE = timezone(timedelta(hours=-4))


def _load_tracked_tenants() -> set[str]:
    """Retorna el set de tenants activos consultando `tasks.tenant`.

    Reemplaza la lista hardcodeada SPRINTS_TRACKED. Considera "activos"
    los tenants que tienen al menos una card en estado pendiente
    (running/ready/blocked/todo) o completada en las últimas 48h,
    para que un sprint recién cerrado siga disparando on_sprint_closed.
    """
    try:
        with sqlite3.connect(str(KANBAN_DB), timeout=10) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            cur = conn.cursor()
            cutoff = int(time.time()) - 48 * 3600
            cur.execute(
                """
                SELECT DISTINCT tenant FROM tasks
                 WHERE tenant IS NOT NULL
                   AND tenant != ''
                   AND (
                       status IN ('running','ready','blocked','todo','queued','in_progress')
                       OR (status = 'done' AND completed_at > ?)
                   )
                """,
                (cutoff,),
            )
            return {row[0] for row in cur.fetchall() if row[0]}
    except Exception:
        return set()


def _log(msg: str) -> None:
    ts = datetime.now(TZ_VE).strftime("%Y-%m-%d %H:%M:%S %Z")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _read_seen_id() -> int:
    try:
        return int(SEEN_ID_FILE.read_text().strip())
    except (FileNotFoundError, ValueError):
        # First run: bootstrap to 7 days ago to avoid reprocessing history
        bootstrap = int(time.time()) - 7 * 86400
        return _events_at_or_after(bootstrap) - 1


def _events_at_or_after(ts: int) -> int:
    """Return the smallest task_events.id whose created_at >= ts, or
    the max id + 1 if none qualify. Used to bootstrap seen_id."""
    try:
        with sqlite3.connect(str(KANBAN_DB), timeout=10) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            cur = conn.cursor()
            cur.execute(
                "SELECT MIN(id) FROM task_events WHERE created_at >= ?",
                (ts,),
            )
            row = cur.fetchone()
            if row and row[0]:
                return int(row[0])
            cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM task_events")
            return int(cur.fetchone()[0])
    except Exception:
        return 0


def _write_seen_id(event_id: int) -> None:
    SEEN_ID_FILE.parent.mkdir(parents=True, exist_ok=True)
    SEEN_ID_FILE.write_text(str(event_id))


def _run_handler(name: str, trigger_kind: str = "tick") -> tuple[int, str]:
    """Run a handler script. Handlers are stand-alone: they read kanban.db
    and decide what to do. The bus only triggers them with a kind tag so
    they can decide scope (e.g. on_sprint_closed only acts on completed
    tasks). Returns (exit_code, stderr)."""
    script = HANDLERS_DIR / f"{name}.py"
    if not script.exists():
        return (127, f"handler script not found: {script}")
    try:
        result = subprocess.run(
            ["python3", str(script), f"--trigger={trigger_kind}"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return (result.returncode, result.stderr.strip() or result.stdout.strip())
    except subprocess.TimeoutExpired:
        return (124, "handler timeout 30s")
    except Exception as e:
        return (1, f"handler exec error: {e}")


def _maybe_run(name: str, trigger_kind: str = "tick") -> dict:
    """Run handler. Exit code semantics (script-backed watchdog pattern):
      0 = action taken (algo que reportar)
      1 = nothing to report (silent skip)
      2+ = real error
    """
    code, stderr = _run_handler(name, trigger_kind)
    is_silent_skip = (code == 1)
    out = {
        "handler": name,
        "exit": code,
        "ok": code in (0, 1),  # 0 = acted, 1 = silent skip
        "fired": code == 0,
        "stderr": stderr[:300] if stderr else "",
    }
    label = "FIRED" if code == 0 else ("skip" if is_silent_skip else "FAIL")
    _log(f"  → {name} (trigger={trigger_kind}) exit={code} {label}: {stderr[:120]}")
    return out


def _fetch_pending_events(conn: sqlite3.Connection, last_id: int) -> list[dict]:
    cur = conn.cursor()
    # Filtra por id > last_id Y created_at > ahora-7d (no procesar
    # eventos arqueológicos). batch=500 evita quedarnos cortos cuando
    # un sprint entero cierra de golpe.
    cutoff = int(time.time()) - 7 * 86400
    cur.execute(
        """
        SELECT e.id, e.task_id, e.kind, e.payload, e.created_at,
               t.status, t.assignee, t.tenant, t.title, t.consecutive_failures
        FROM task_events e
        LEFT JOIN tasks t ON t.id = e.task_id
        WHERE e.id > ? AND e.created_at > ?
          AND e.kind NOT IN ('heartbeat','commented','linked','claim_rejected')
        ORDER BY e.id ASC
        LIMIT 500
        """,
        (last_id, cutoff),
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _dispatch_event(ev: dict, tracked_tenants: set[str]) -> list[dict]:
    """Return list of handler results for this event."""
    kind = ev.get("kind") or ""
    status = ev.get("status") or ""
    tenant = ev.get("tenant") or ""
    cf = ev.get("consecutive_failures") or 0
    results: list[dict] = []
    # on_sprint_closed: task done + tenant tracked (consulta dinámica)
    if kind == "completed" and status == "done" and tenant in tracked_tenants:
        results.append(_maybe_run("on_sprint_closed", kind))
    # on_card_stuck: blocked con cf>=2, o gave_up, o crashed con cf>=2
    if (kind == "blocked" and cf >= 2) or kind in ("gave_up", "crashed"):
        results.append(_maybe_run("on_card_stuck", kind))
    return results


def _check_idle(conn: sqlite3.Connection) -> None:
    """Check dispatcher idle (>2h sin eventos relevantes) — fire
    on_dispatcher_idle con circuit breaker 1/24h.

    Ignora eventos cuyo `payload` contiene ``"origin":"auto-`` (reboots
    auto-R2, auto-recovery, etc.) para no resetear el contador de
    inactividad con ruido de Background.
    """
    cur = conn.cursor()
    cur.execute(
        """
        SELECT MAX(id) FROM task_events
        WHERE kind IN ('completed','spawned','blocked','gave_up','crashed')
          AND (payload IS NULL
               OR payload NOT LIKE '%"origin":"auto-%'
               OR instr(payload,'"origin":"auto-') = 0)
        """
    )
    row = cur.fetchone()
    last_rel = (row[0] or 0)
    if not last_rel:
        return
    cur.execute("SELECT created_at FROM task_events WHERE id=?", (last_rel,))
    last_at = cur.fetchone()[0]
    age = time.time() - float(last_at)
    if age < 7200:  # 2h
        return
    # check circuit breaker
    notify_flag = Path("/tmp/handler-dispatcher-idle-notified")
    if notify_flag.exists():
        try:
            mtime = notify_flag.stat().st_mtime
            if time.time() - mtime < 86400:  # 24h
                return
        except OSError:
            pass
    # check active in-progress
    cur.execute(
        "SELECT COUNT(*) FROM tasks WHERE status IN ('running','in_progress','queued','ready')"
    )
    active = cur.fetchone()[0]
    if active == 0:
        return
    res = _maybe_run("on_dispatcher_idle", "idle")
    if res.get("fired"):
        notify_flag.write_text(str(int(time.time())))


def _check_memory() -> None:
    """Check MEMORY.md size — fire on_memory_pressure si supera el 85% del límite."""
    try:
        MEMORY_FILE = Path.home() / ".hermes" / "memories" / "MEMORY.md"
        if not MEMORY_FILE.exists():
            return
        chars = len(MEMORY_FILE.read_text(errors="ignore"))
        MAX_CHARS = 10000
        usage_pct = (chars / MAX_CHARS) * 100
    except OSError:
        return
    if usage_pct < 85.0:
        return
    _maybe_run("on_memory_pressure", "memory_pressure")


def tick() -> int:
    """Process all pending events; return number of handlers that FIRED
    (exit 0). Silent-skips (exit 1) don't count."""
    if not KANBAN_DB.exists():
        _log(f"kanban.db no existe en {KANBAN_DB}")
        return 0
    last_id = _read_seen_id()
    fired = 0
    tracked_tenants = _load_tracked_tenants()
    with sqlite3.connect(str(KANBAN_DB), timeout=10) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        events = _fetch_pending_events(conn, last_id)
        if events:
            _log(f"Procesando {len(events)} eventos nuevos (desde id={last_id})")
        for ev in events:
            results = _dispatch_event(ev, tracked_tenants)
            fired += sum(1 for r in results if r.get("fired"))
            if ev.get("id"):
                _write_seen_id(ev["id"])
        # checks sin evento: idle y memory
        _check_idle(conn)
    _check_memory()
    return fired


def watch(interval: int = 60) -> int:
    _log(f"event-bus watch iniciado (intervalo {interval}s, pid {os.getpid()})")
    while True:
        try:
            tick()
        except Exception as e:
            _log(f"tick error: {e}")
        time.sleep(interval)


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in {"tick", "watch"}:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "tick":
        result = tick()
        if result > 0:
            print(json.dumps({"fired": result, "ts": int(time.time())}))
        else:
            print(json.dumps({"fired": 0, "ts": int(time.time()), "note": "no handlers fired"}))
        return 0
    if cmd == "watch":
        interval = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        watch(interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
