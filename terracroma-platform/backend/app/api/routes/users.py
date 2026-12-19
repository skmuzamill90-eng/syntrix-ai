from app.core.database import DatabaseSession

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.schemas.api_schemas import GroqConfigRequest, UserRoleUpdateRequest
from app.services.groq_service import get_groq_status, update_groq_config

router = APIRouter(prefix="/users", tags=["Users & System Config"])


@router.get("")
def list_users(user=Depends(require_admin), conn: DatabaseSession = Depends(get_db)):
    rows = conn.execute(
        "SELECT id, email, full_name, role_name, department, is_active, created_at FROM users ORDER BY id ASC"
    ).fetchall()
    return {"users": [dict(r) for r in rows]}


@router.patch("/{user_id}")
def update_user_role(
    user_id: int,
    req: UserRoleUpdateRequest,
    admin=Depends(require_admin),
    conn: DatabaseSession = Depends(get_db),
):
    existing = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")
    conn.execute(
        "UPDATE users SET role_name = ?, is_active = ? WHERE id = ?",
        (req.role_name, 1 if req.is_active else 0, user_id),
    )
    conn.commit()
    return {"updated": True, "user_id": user_id, "role_name": req.role_name, "is_active": req.is_active}


@router.get("/system/config-status")
def system_config_status(user=Depends(get_current_user)):
    return get_groq_status()


@router.post("/system/groq-config")
def configure_groq(req: GroqConfigRequest, admin=Depends(require_admin)):
    return update_groq_config(req.groq_api_key, req.groq_model)
