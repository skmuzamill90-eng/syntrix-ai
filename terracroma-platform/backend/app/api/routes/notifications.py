from app.core.database import DatabaseSession

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.database import get_db
from app.services.notification_service import list_notifications, mark_all_read, mark_notification_read

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def get_notifications(unread_only: bool = False, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    items = list_notifications(conn, unread_only=unread_only)
    unread_count = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
    return {"notifications": items, "unread_count": unread_count}


@router.post("/{notification_id}/read")
def read_one(notification_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    mark_notification_read(conn, notification_id)
    return {"ok": True}


@router.post("/read-all")
def read_all(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    mark_all_read(conn)
    return {"ok": True}
