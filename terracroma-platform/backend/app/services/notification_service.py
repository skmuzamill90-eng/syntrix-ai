"""Notification and Alert Service."""
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional


def create_notification(
    conn: sqlite3.Connection,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[int] = None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO notifications (
            alert_type, severity, title, message, related_entity_type, related_entity_id, is_read, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (alert_type, severity, title, message, related_entity_type, related_entity_id, datetime.utcnow().isoformat()),
    )
    return cur.lastrowid


def list_notifications(conn: sqlite3.Connection, unread_only: bool = False) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM notifications"
    if unread_only:
        sql += " WHERE is_read = 0"
    sql += " ORDER BY id DESC LIMIT 100"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def mark_notification_read(conn: sqlite3.Connection, notification_id: int):
    conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
    conn.commit()


def mark_all_read(conn: sqlite3.Connection):
    conn.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
    conn.commit()
