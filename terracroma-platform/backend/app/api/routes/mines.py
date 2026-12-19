from app.core.database import DatabaseSession
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.api_schemas import MineCreateRequest

router = APIRouter(prefix="/mines", tags=["Mines"])


@router.get("")
def list_mines(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    rows = conn.execute("SELECT * FROM mines ORDER BY name ASC").fetchall()
    return {"mines": [dict(r) for r in rows]}


@router.post("")
def create_mine(req: MineCreateRequest, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    existing = conn.execute("SELECT id FROM mines WHERE LOWER(name) = LOWER(?)", (req.name,)).fetchone()
    if existing:
        raise HTTPException(status_code=400, detail="Mine already exists")
    now = datetime.utcnow().isoformat()
    cur = conn.execute(
        "INSERT INTO mines (name, code, subsidiary, state, mineral_type, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (req.name, req.code, req.subsidiary, req.state, req.mineral_type, req.status, now),
    )
    conn.commit()
    return {"id": cur.lastrowid, "name": req.name, "subsidiary": req.subsidiary}
