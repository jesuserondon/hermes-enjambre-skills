#!/usr/bin/env python3
"""
health-check.py — Audita la salud de los crons y dispatcher de Hermes.
Auto-healing con circuit breaker y notificaciones Telegram.
"""

import sys
import os
import json
import sqlite3
import time
from pathlib import Path

CRON_JSON = Path.home() / ".hermes" / "cron" / "jobs.json"
KANBAN_DB = Path.home() / ".hermes" / "kanban.db"
WATCHER_LOG = Path.home() / ".hermes" / "kanban" / "watcher.log"
REPAIR_STATE_FILE = Path("/tmp/health-check-repairs.json")

def load_repairs() -> dict:
    if REPAIR_STATE_FILE.exists():
        try:
            return json.loads(REPAIR_STATE_FILE.read_text())
        except Exception:
            pass
    return {}

def save_repairs(state: dict) -> None:
    REPAIR_STATE_FILE.write_text(json.dumps(state))

def is_sprint_active() -> bool:
    if not KANBAN_DB.exists():
        return False
    try:
        conn = sqlite3.connect(str(KANBAN_DB), timeout=5)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM tasks WHERE title LIKE 'Sprint %: W%' AND status NOT IN ('done', 'archived')")
        cnt = cur.fetchone()[0]
        conn.close()
        return cnt > 0
    except Exception:
        return False

def main() -> int:
    if not CRON_JSON.exists():
        print("Error: jobs.json missing", file=sys.stderr)
        return 3

    try:
        with open(CRON_JSON, 'r', encoding='utf-8') as f:
            cron_data = json.load(f)
    except Exception as e:
        print(f"Error reading jobs.json: {e}", file=sys.stderr)
        return 4

    repairs = load_repairs()
    modified = False
    alerts = []
    
    # 1. Monitorear crons del bus y watcher
    essential_crons = ["enjambre-event-bus", "kanban-watcher"]
    
    # Encontrar cron activo de briefing y validar si el sprint está activo
    active_sprint = is_sprint_active()
    for job in cron_data.get("jobs", []):
        if "Seguimiento Contextual Sprint" in job["name"]:
            if active_sprint:
                # Solo tratamos el briefing como esencial si el sprint sigue activo
                essential_crons.append(job["name"])

    for job in cron_data.get("jobs", []):
        name = job["name"]
        if name in essential_crons:
            # Re-activar si está deshabilitado
            if not job.get("enabled", True):
                fail_count = repairs.get(name, 0)
                if fail_count < 3:
                    job["enabled"] = True
                    job["state"] = "scheduled"
                    repairs[name] = fail_count + 1
                    modified = True
                    alerts.append(f"🔧 **Auto-healing:** Reactivado cron `{name}` (Intento {fail_count+1}/3)")
                else:
                    alerts.append(f"🚨 **Circuit Breaker:** Cron `{name}` ha fallado consecutivamente. Requiere atención humana.")

    if modified:
        try:
            with open(CRON_JSON, 'w', encoding='utf-8') as f:
                json.dump(cron_data, f, indent=2)
            save_repairs(repairs)
        except Exception as e:
            alerts.append(f"❌ Error al escribir jobs.json: {e}")

    # Resetear contadores de los crons recuperados
    for name in list(repairs.keys()):
        still_running = False
        for job in cron_data.get("jobs", []):
            if job["name"] == name and job.get("enabled", True):
                still_running = True
        if still_running:
            repairs[name] = 0
    save_repairs(repairs)

    # 2. Monitorear mtime de watcher.log (debe actualizarse en los últimos 5 minutos)
    if WATCHER_LOG.exists():
        mtime = WATCHER_LOG.stat().st_mtime
        elapsed = time.time() - mtime
        if elapsed > 300:  # 5 minutos
            alerts.append(f"⚠️ **Alerta:** kanban-watcher log no se ha actualizado en los últimos {int(elapsed//60)} minutos. Posible inactividad del dispatcher.")
    else:
        alerts.append("⚠️ **Alerta:** watcher.log no existe. Kanban-watcher podría estar inactivo.")

    # 3. Decidir exit codes y salida de Telegram
    if alerts:
        print("\n".join(alerts))
        sys.exit(2)  # Hay alertas, entregar a Telegram
    else:
        sys.exit(1)  # Todo saludable, salida silenciosa

if __name__ == "__main__":
    main()
