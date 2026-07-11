#!/usr/bin/env python3
"""
sprint-launcher.py — Lee un plan.md y crea las cards Kanban,
task_links, cron de briefing, y verifica duplicados + crons esenciales.

Uso: python3 sprint-launcher.py --plan 02_plan_sprint_N.md
"""

import sys
import os
import re
import uuid
import json
import sqlite3
import argparse
import hashlib
from datetime import datetime

# ─── Config ──────────────────────────────────────────────
KANBAN_DB = os.path.expanduser("~/.hermes/kanban.db")
CRON_JSON = os.path.expanduser("~/.hermes/cron/jobs.json")
TELEGRAM_CHAT_ID = "1061890289"
TELEGRAM_CHAT_NAME = "Tu Mente Sabia"
PLATFORM = "telegram"

def parse_plan(plan_path):
    if not os.path.exists(plan_path):
        print(f"Error: El archivo de plan {plan_path} no existe.")
        return None

    with open(plan_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extraer el número de sprint del H1 o frontmatter
    sprint_match = re.search(r'Sprint\s+(\d+)', content, re.IGNORECASE)
    sprint_num = int(sprint_match.group(1)) if sprint_match else 4
    sprint_name = f"Sprint {sprint_num}"

    h1_match = re.search(r'^#\s+(.*)', content)
    if h1_match:
        sprint_name = h1_match.group(1).strip()

    waves = []
    current_wave = None
    lines = content.split('\n')
    in_table = False

    for line in lines:
        line = line.strip()
        if not line:
            continue

        wave_match = re.search(r'^##\s+Wave\s+(\d+)', line, re.IGNORECASE)
        if wave_match:
            current_wave = f"W{wave_match.group(1)}"
            in_table = False
            continue

        if current_wave and line.startswith('|') and ('Card' in line or 'Assignee' in line):
            in_table = True
            continue

        if in_table and line.startswith('|'):
            if '---|' in line or ':---' in line:
                continue
            parts = [p.strip() for p in line.split('|')[1:-1]]
            if len(parts) >= 2:
                card_part = parts[0]
                assignee = parts[1]
                body_part = parts[3] if len(parts) >= 4 else ""

                card_match = re.search(r'W\d+-[A-Za-z0-9_-]+', card_part)
                if card_match:
                    card_code = card_match.group(0)
                    
                    parents = []
                    parents_match = re.search(r'Parents=\\[([^\\]]+)\\]', line)
                    if parents_match:
                        parents = [p.strip() for p in parents_match.group(1).split(',')]

                    waves.append({
                        "wave": current_wave,
                        "card": card_code,
                        "assignee": assignee,
                        "body": f"{card_part} - {body_part}",
                        "parents": parents
                    })

    if not waves:
        print("Error: No se encontraron Waves o tareas en el plan.")
        return None

    return {
        "sprint_num": sprint_num,
        "sprint_name": sprint_name,
        "tasks": waves
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True)
    args = parser.parse_args()

    plan = parse_plan(args.plan)
    if not plan:
        sys.exit(1)

    if not os.path.exists(KANBAN_DB):
        print(f"Error: Base de datos {KANBAN_DB} no encontrada.")
        sys.exit(2)

    print(f"Lanzando {plan['sprint_name']} deterministamente...")

    conn = sqlite3.connect(KANBAN_DB)
    cur = conn.cursor()

    try:
        cur.execute("BEGIN TRANSACTION")
        
        # 1. De-duplicar tarjetas pre-existentes
        cur.execute("SELECT id, title FROM tasks WHERE title LIKE 'W%' AND status != 'archived'")
        existing_tasks = cur.fetchall()
        titles_seen = {}
        archived_count = 0
        for tid, title in existing_tasks:
            if title in titles_seen:
                cur.execute("UPDATE tasks SET status='archived' WHERE id=?", (tid,))
                archived_count += 1
            else:
                titles_seen[title] = tid

        # 2. Crear las tarjetas y enlazarlas
        created_tasks = {}
        now = int(datetime.utcnow().timestamp())

        for t in plan["tasks"]:
            card_name = t["card"]
            id_hash = hashlib.md5(f"{plan['sprint_name']}_{card_name}".encode()).hexdigest()[:8]
            task_id = f"t_{id_hash}"
            title = f"{plan['sprint_name']}: {card_name}"
            status = "ready" if not t["parents"] else "todo"

            cur.execute(
                """
                INSERT OR IGNORE INTO tasks (id, title, body, assignee, status, created_at, workspace_kind)
                VALUES (?, ?, ?, ?, ?, ?, 'scratch')
                """,
                (task_id, title, t["body"], t["assignee"], status, now)
            )
            created_tasks[card_name] = task_id

        # 3. Crear links de dependencias (task_links)
        for t in plan["tasks"]:
            child_id = created_tasks[t["card"]]
            for parent_card in t["parents"]:
                if parent_card in created_tasks:
                    parent_id = created_tasks[parent_card]
                    cur.execute(
                        "INSERT OR IGNORE INTO task_links (parent_id, child_id) VALUES (?, ?)",
                        (parent_id, child_id)
                    )

        # 4. Comentar en la primera tarjeta
        first_card = plan["tasks"][0]["card"]
        first_task_id = created_tasks[first_card]
        
        comment_body = f"Sprint {plan['sprint_num']} lanzado automáticamente por Antigravity. Creadas {len(created_tasks)} cards, {archived_count} duplicados limpios."
        
        cur.execute(
            "INSERT INTO task_comments (task_id, author, body, created_at) VALUES (?, 'system', ?, ?)",
            (first_task_id, "system", comment_body, now)
        )
        cur.execute(
            "INSERT INTO task_events (task_id, kind, payload, created_at) VALUES (?, 'commented', ?, ?)",
            (first_task_id, "commented", json.dumps({"author": "system", "len": len(comment_body)}), now)
        )

        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Error durante la transacción SQLite: {e}")
        conn.close()
        sys.exit(3)
        
    conn.close()

    # 5. Crear e inyectar el cron en jobs.json
    cron_name = f"Seguimiento Contextual Sprint {plan['sprint_num']}"
    if os.path.exists(CRON_JSON):
        with open(CRON_JSON, 'r', encoding='utf-8') as f:
            cron_data = json.load(f)

        exists = any(j["name"] == cron_name for j in cron_data.get("jobs", []))
        if not exists:
            new_job = {
                "id": uuid.uuid4().hex[:12],
                "name": cron_name,
                "prompt": "",
                "skills": [],
                "skill": None,
                "model": None,
                "provider": None,
                "base_url": None,
                "script": "enjambre-status-briefing.py",
                "no_agent": True,
                "context_from": None,
                "schedule": {
                    "kind": "interval",
                    "minutes": 5,
                    "display": "every 5m"
                },
                "schedule_display": "every 5m",
                "repeat": {
                    "times": None,
                    "completed": 0
                },
                "enabled": True,
                "state": "scheduled",
                "paused_at": None,
                "paused_reason": None,
                "created_at": datetime.utcnow().isoformat() + '-04:00',
                "next_run_at": None,
                "last_run_at": None,
                "last_status": None,
                "last_error": None,
                "last_delivery_error": None,
                "deliver": "telegram",
                "origin": {
                    "platform": "telegram",
                    "chat_id": "1061890289",
                    "chat_name": "Tu Mente Sabia",
                    "thread_id": None
                }
            }
            cron_data["jobs"].append(new_job)
            
            with open(CRON_JSON, 'w', encoding='utf-8') as f:
                json.dump(cron_data, f, indent=2)

    # 6. Levantar crons esenciales
    if os.path.exists(CRON_JSON):
        with open(CRON_JSON, 'r', encoding='utf-8') as f:
            cron_data = json.load(f)
            
        modified = False
        for job in cron_data.get("jobs", []):
            if job["name"] in ("enjambre-event-bus", "kanban-watcher", cron_name):
                if not job.get("enabled", True):
                    job["enabled"] = True
                    job["state"] = "scheduled"
                    modified = True
                    
        if modified:
            with open(CRON_JSON, 'w', encoding='utf-8') as f:
                json.dump(cron_data, f, indent=2)

    print(f"Lanzamiento completado con éxito: {len(created_tasks)} cards, {archived_count} duplicados.")

if __name__ == '__main__':
    main()
