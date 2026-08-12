import os
import sqlite3
from contextlib import closing
from pathlib import Path

from app.agent import extract_order_id, run


ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("APP_DATA_DIR", ROOT / "data")) / "sessions.db"


def get_pending(session_id, path=DB_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS session_state "
            "(session_id TEXT PRIMARY KEY, pending_action TEXT NOT NULL)"
        )
        row = db.execute(
            "SELECT pending_action FROM session_state WHERE session_id = ?", (session_id,)
        ).fetchone()
    return row[0] if row else None


def set_pending(session_id, action, path=DB_PATH):
    get_pending(session_id, path)
    with closing(sqlite3.connect(path)) as db, db:
        if action:
            db.execute(
                "INSERT INTO session_state VALUES (?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET pending_action = excluded.pending_action",
                (session_id, action),
            )
        else:
            db.execute("DELETE FROM session_state WHERE session_id = ?", (session_id,))


def chat(session_id, message, agent_fn=run, path=DB_PATH):
    pending = get_pending(session_id, path)
    order_id = extract_order_id(message)
    resumed = pending == "query_logistics" and order_id is not None
    if pending == "query_logistics" and not order_id:
        result = {
            "route": "logistics_tool",
            "answer": "还需要订单号才能继续查询物流。",
            "steps": [],
        }
    else:
        effective_message = f"订单{order_id}的快递现在到哪里了" if resumed else message
        result = agent_fn(effective_message)
    waiting = (
        result.get("route") == "logistics_tool"
        and not result.get("steps")
        and "订单号" in result.get("answer", "")
    )
    set_pending(session_id, "query_logistics" if waiting else None, path)
    return {
        "session_id": session_id,
        "resumed": resumed,
        "pending_action": get_pending(session_id, path),
        **result,
    }
