"""
Authentication service - password hashing, JWT tokens, FastAPI dependencies.
"""
import asyncio
import re
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import bcrypt
from sqlalchemy import text

import config
from database import SessionLocal
from models.db_models import UserModel, RevokedTokenModel

bearer_scheme = HTTPBearer(auto_error=False)

# Cookie names
ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"

_PASSWORD_PATTERN = re.compile(r'^(?=.*[A-Za-z])(?=.*\d).{8,}$')


def validate_password_strength(password: str) -> None:
    """Raise ValueError if password does not meet complexity requirements."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")
    if not re.search(r'[A-Za-z]', password):
        raise ValueError("Password must contain at least one letter")
    if not re.search(r'\d', password):
        raise ValueError("Password must contain at least one number")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def _make_jti() -> str:
    return str(uuid.uuid4()).replace("-", "")


def create_access_token(user_id: int, role: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "exp": expire,
        "jti": _make_jti(),
    }
    return jwt.encode(payload, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    expire = datetime.utcnow() + timedelta(days=config.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "exp": expire,
        "jti": _make_jti(),
    }
    return jwt.encode(payload, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, config.JWT_SECRET_KEY, algorithms=[config.JWT_ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def revoke_token(jti: str, expires_at: datetime) -> None:
    """Store a token JTI in the revoked list."""
    db = SessionLocal()
    try:
        existing = db.query(RevokedTokenModel).filter(RevokedTokenModel.jti == jti).first()
        if not existing:
            db.add(RevokedTokenModel(jti=jti, expires_at=expires_at))
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def is_token_revoked(jti: str) -> bool:
    if not jti:
        return False
    db = SessionLocal()
    try:
        row = db.query(RevokedTokenModel).filter(RevokedTokenModel.jti == jti).first()
        return row is not None
    finally:
        db.close()


def purge_expired_revoked_tokens() -> None:
    """Remove expired entries to keep the revoked_tokens table small."""
    db = SessionLocal()
    try:
        db.query(RevokedTokenModel).filter(RevokedTokenModel.expires_at < datetime.utcnow()).delete()
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


# ─── DB lookup functions (synchronous, called via asyncio.to_thread) ─────────

def get_user_by_email(email: str) -> Optional[UserModel]:
    db = SessionLocal()
    try:
        return db.query(UserModel).filter(UserModel.email == email).first()
    finally:
        db.close()


def get_user_by_id(user_id: int) -> Optional[UserModel]:
    db = SessionLocal()
    try:
        return db.query(UserModel).filter(UserModel.id == user_id).first()
    finally:
        db.close()


def create_user_atomic(email: str, password: str, full_name: str) -> UserModel:
    """
    Create user inside a serializable transaction so that only the very first
    registration ever receives the admin role, even under concurrent requests.
    """
    db = SessionLocal()
    try:
        # SERIALIZABLE prevents phantom reads; two concurrent first-user
        # registrations cannot both see count == 0.
        db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))
        count = db.query(UserModel).count()
        role = "admin" if count == 0 else "analyst"
        user = UserModel(
            email=email.lower().strip(),
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def count_users() -> int:
    db = SessionLocal()
    try:
        return db.query(UserModel).count()
    finally:
        db.close()


def list_all_users(limit: int = 100, offset: int = 0) -> list:
    db = SessionLocal()
    try:
        rows = (
            db.query(UserModel)
            .order_by(UserModel.created_at.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )
        return [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else "",
            }
            for u in rows
        ]
    finally:
        db.close()


def update_user_role(user_id: int, role: str) -> bool:
    db = SessionLocal()
    try:
        user = db.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        user.role = role
        user.updated_at = datetime.utcnow()
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def deactivate_user(user_id: int, active: bool) -> bool:
    db = SessionLocal()
    try:
        user = db.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        user.is_active = active
        user.updated_at = datetime.utcnow()
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_user_profile(user_id: int, full_name: str, email: str) -> bool:
    db = SessionLocal()
    try:
        user = db.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        user.full_name = full_name.strip()
        user.email = email.lower().strip()
        user.updated_at = datetime.utcnow()
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_user_password(user_id: int, new_password_hash: str) -> bool:
    db = SessionLocal()
    try:
        user = db.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        user.password_hash = new_password_hash
        user.updated_at = datetime.utcnow()
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ─── FastAPI Dependencies ─────────────────────────────────────────────────────

async def get_current_user(
    request: Request = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    # Prefer Authorization header; fall back to HttpOnly cookie
    token: Optional[str] = None
    if credentials:
        token = credentials.credentials
    elif request is not None:
        token = request.cookies.get(ACCESS_COOKIE)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(token)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")

    jti = payload.get("jti")
    if await asyncio.to_thread(is_token_revoked, jti):
        raise HTTPException(status_code=401, detail="Token has been revoked")

    user_id = int(payload["sub"])
    user = await asyncio.to_thread(get_user_by_id, user_id)

    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account deactivated")

    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "jti": jti,
    }


def require_role(allowed_roles: list):
    async def role_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user['role']}' does not have permission",
            )
        return current_user
    return role_checker
