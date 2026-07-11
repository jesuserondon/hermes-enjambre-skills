#!/usr/bin/env python3
"""
enjambre-status-briefing.py

Briefing consolidado cada 5min via Telegram al chat principal.
Auto-pausa cuando todas las cards del sprint están completas.
"""

from __future__ import annotations
import json
import sqlite3
import sys
import time
import os
import re
import hashlib
from pathlib import Path

KANBAN_DB = Path.home() / ".hermes" / "kanban.db"
CRON_JSON = Path.home() / ".hermes" / "cron" / "jobs.json"
STATE_FILE = Path("/tmp/enjambre-briefing-state.json")

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"last_status_hash": ""}

def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state))

def get_sprint_tasks() -> list:
    conn = sqlite3.connect(str(KANBAN_DB), timeout=10)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Encontrar el número de sprint activo más alto
    cur.execute("SELECT title FROM tasks WHERE title LIKE 'Sprint %: W%' AND status != 'archived'")
    titles = [r[0] for r in cur.fetchall()]
    sprint_nums = []
    for t in titles:
        m = re.search(r'Sprint\s+(\d+):', t, re.IGNORECASE)
        if m:
            sprint_nums.append(int(m.group(1)))
            
    if not sprint_nums:
        conn.close()
        return []
        
    active_sprint = max(sprint_nums)
    
    cur.execute(
        """
        SELECT id, title, status, assignee, last_failure_error, completed_at, started_at
        FROM tasks
        WHERE title LIKE ? AND status != 'archived'
        ORDER BY title ASC
        """,
        (f"%Sprint {active_sprint}%: W%",)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def auto_pause_cron(sprint_num: int) -> None:
    cron_name = f"Seguimiento Contextual Sprint {sprint_num}"
    if CRON_JSON.exists():
        try:
            with open(CRON_JSON, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            modified = False
            for job in data.get("jobs", []):
                if job["name"] == cron_name and job.get("enabled", True):
                    job["enabled"] = False
                    job["state"] = "paused"
                    modified = True
            
            if modified:
                with open(CRON_JSON, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2)
        except Exception:
            pass

def main() -> int:
    if not KANBAN_DB.exists():
        print("Kanban DB missing", file=sys.stderr)
        return 1
        
    tasks = get_sprint_tasks()
    if not tasks:
        print("No active sprint tasks found.")
        return 0
        
    sprint_match = re.search(r'Sprint\s+(\d+)', tasks[0]["title"], re.IGNORECASE)
    sprint_num = int(sprint_match.group(1)) if sprint_match else 4
    
    waves = {}
    all_done = True
    status_summary = {"done": 0, "running": 0, "ready": 0, "blocked": 0, "todo": 0}
    
    for t in tasks:
        card_match = re.search(r'W\d+-[A-Za-z0-9_-]+', t["title"])
        card_code = card_match.group(0) if card_match else t["title"]
        wave_prefix = card_code.split('-')[0] if '-' in card_code else "W1"
        
        if wave_prefix not in waves:
            waves[wave_prefix] = []
            
        status = t["status"]
        if status != "done":
            all_done = False
            
        icon = "⌛"
        status_key = "todo"
        
        if status == "done":
            icon = "🟢"
            status_key = "done"
        elif status in ("running", "claimed", "in_progress"):
            icon = "🟡"
            status_key = "running"
        elif status in ("blocked", "crashed", "gave_up"):
            icon = "🔴"
            status_key = "blocked"
        elif status == "ready":
            icon = "⌛"
            status_key = "ready"
            
        status_summary[status_key] += 1
        
        waves[wave_prefix].append({
            "card": card_code,
            "icon": icon,
            "status": status,
            "assignee": t["assignee"],
            "error": t["last_failure_error"],
            "started_at": t["started_at"]
        })
        
    # Usar hashlib.md5 para hash determinista del estado
    tasks_serialized = json.dumps(tasks, sort_keys=True)
    status_hash = hashlib.md5(tasks_serialized.encode()).hexdigest()
    
    state = load_state()
    if state.get("last_status_hash") == status_hash:
        return 0
        
    save_state({"last_status_hash": status_hash})
    
    timestamp = time.strftime('%d %b %H:%M:%S')
    lines = [
        "╔══════════════════════════════════════════╗",
        f"║  📊 Sprint {sprint_num} — {timestamp} VET  ║",
        "║  ⏱️ Monitoreo de Ondas y Gaps             ║",
        "╚══════════════════════════════════════════╝",
        ""
    ]
    
    for wave_name in sorted(waves.keys()):
        wave_tasks = waves[wave_name]
        wave_done = all(t["status"] == "done" for t in wave_tasks)
        if wave_done:
            lines.append(f"🟢 **Wave {wave_name[1:]}** —— **COMPLETA ✅**")
        else:
            lines.append(f"📦 **Wave {wave_name[1:]}:**")
            for t in wave_tasks:
                line_str = f"  {t['icon']} {t['card']}: {t['status']}"
                if t['status'] in ("running", "claimed", "in_progress"):
                    if t['started_at']:
                        elapsed = (int(time.time()) - int(t['started_at'])) // 60
                        line_str += f" 🔄 ({elapsed} min)"
                        if elapsed > 10:
                            line_str += " ⚠️ *posible hang?*"
                lines.append(line_str)
                if t['status'] in ("blocked", "crashed", "gave_up") and t['error']:
                    lines.append(f"     └─ 🚧 *Error:* `{t['error'][:80]}`")
        lines.append("")
        
    lines.append(f"📈 **Resumen:** {status_summary['done']} done ● {status_summary['running']} running ● {status_summary['ready'] + status_summary['todo']} ready/todo ● {status_summary['blocked']} blocked")
    
    if all_done:
        lines.append("\n🏁 **Sprint completado con éxito — briefing desactivado automáticamente.**")
        auto_pause_cron(sprint_num)
        
    msg = "\n".join(lines)
    print(msg)
    return 0

if __name__ == "__main__":
    sys.exit(main())
