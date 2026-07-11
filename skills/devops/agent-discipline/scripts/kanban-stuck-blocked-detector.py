#!/usr/bin/env python3
"""
kanban-stuck-blocked-detector.py

Watchdog zero-LLM que detecta cards Kanban que llevan >N minutos en estado
`blocked` con `consecutive_failures>=1` y NO son del tipo "review-required"
(que es estado legítimo, no requiere acción inmediata).

Inspirado en:
- BUG 8/9 del 15-jun (cron LLM notifier muerto silenciosamente)
- Lección 2026-06-18 06:30 VE (5h gap con 2 cards en blocked sin unblock)
- R11 de agent-discipline (después de fix de config, unblock same turn)

Uso:
    python3 kanban-stuck-blocked-detector.py [umbral_minutos]

Default: 30 minutos.

Output:
    - stdout: línea por card stuck (si hay) — incluyendo RECETA R11
    - exit 0: sin stuck (silent)
    - exit 1: hay stuck (alerta)

Delivery: este script se usa como `script` de un cron `no_agent=True` con
`deliver: local` (ver `hermes-orchestrator-system` → "Watchdogs notify the
orchestrator, not the user directly"). NUNCA `deliver: telegram`.
"""

from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

KANBAN_DB = Path.home() / ".hermes" / "kanban.db"
DEFAULT_UMBRAL_MINUTOS = 30


def main() -> int:
    umbral = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_UMBRAL_MINUTOS
    if not KANBAN_DB.exists():
        print(f"[ERROR] Kanban DB no existe: {KANBAN_DB}", file=sys.stderr)
        return 1

    ahora = int(time.time())
    umbral_seg = umbral * 60

    try:
        conn = sqlite3.connect(str(KANBAN_DB))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Cards que llevan más de `umbral` minutos en blocked, con al menos
        # 1 failure consecutivo, y cuyo error NO sea review-required.
        cur.execute(
            """
            SELECT id, title, assignee, consecutive_failures,
                   substr(last_failure_error, 1, 200) AS err,
                   started_at, claim_expires,
                   (? - COALESCE(started_at, ?)) AS age_seg
              FROM tasks
             WHERE status = 'blocked'
               AND consecutive_failures >= 1
               AND (last_failure_error IS NULL
                    OR (last_failure_error NOT LIKE '%review-required%'
                        AND last_failure_error NOT LIKE '%review_required%'))
               AND (? - COALESCE(started_at, ?)) > ?
             ORDER BY age_seg DESC
            """,
            (ahora, ahora, ahora, ahora, umbral_seg),
        )
        rows = cur.fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"[ERROR] sqlite: {e}", file=sys.stderr)
        return 1

    if not rows:
        # Silent — patron watchdog
        return 0

    print(f"[WARN] {len(rows)} card(s) Kanban en 'blocked' > {umbral}min sin review-required:")
    for r in rows:
        mins = r["age_seg"] // 60
        err_short = (r["err"] or "(sin error)").replace("\n", " ")[:80]
        print(
            f"  - {r['id']} | {r['assignee']} | {mins}min | "
            f"failures={r['consecutive_failures']} | "
            f"{r['title'][:50]} | err: {err_short}"
        )

    print("")
    print("RECETA R11 (agent-discipline):")
    print("  1. sqlite3 ~/.hermes/kanban.db \"SELECT id, last_failure_error FROM tasks WHERE id='<ID>'\"")
    print("  2. Verificar fix en disco (ls/cat/stat/curl)")
    print("  3. sqlite3 ~/.hermes/kanban.db \"UPDATE tasks SET consecutive_failures=0, last_failure_error=NULL WHERE id='<ID>'\"")
    print("  4. hermes kanban unblock <ID>")
    print("  5. Esperar 60s tick del dispatcher, verificar running")
    return 1


if __name__ == "__main__":
    sys.exit(main())
