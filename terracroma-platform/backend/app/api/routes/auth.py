from app.core.database import DatabaseSession
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas.api_schemas import TokenResponse, UserLoginRequest, UserRegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
def register(req: UserRegisterRequest, conn: DatabaseSession = Depends(get_db)):
    existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (req.email,)).fetchone()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    role_row = conn.execute("SELECT id FROM roles WHERE name = ?", (req.role_name,)).fetchone()
    role_id = role_row["id"] if role_row else None
    now = datetime.utcnow().isoformat()
    hashed = hash_password(req.password)

    cur = conn.execute(
        """
        INSERT INTO users (email, full_name, hashed_password, role_id, role_name, department, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (req.email.lower(), req.full_name, hashed, role_id, req.role_name, req.department, now),
    )
    user_id = cur.lastrowid
    conn.execute(
        "INSERT INTO audit_logs (user_id, user_email, action, entity_type, entity_id, details, created_at) VALUES (?, ?, 'USER_REGISTER', 'user', ?, ?, ?)",
        (user_id, req.email.lower(), user_id, f"Registered with role {req.role_name}", now),
    )
    conn.commit()

    token = create_access_token(subject=req.email.lower(), role=req.role_name, user_id=user_id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "email": req.email.lower(), "full_name": req.full_name, "role_name": req.role_name, "department": req.department},
    }


@router.post("/login", response_model=TokenResponse)
def login(req: UserLoginRequest, conn: DatabaseSession = Depends(get_db)):
    user = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (req.email,)).fetchone()
    if not user or not verify_password(req.password, user["hashed_password"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    token = create_access_token(subject=user["email"], role=user["role_name"], user_id=user["id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role_name": user["role_name"],
            "department": user["department"],
        },
    }


@router.get("/me")
def me(user=Depends(get_current_user)):
    return user
