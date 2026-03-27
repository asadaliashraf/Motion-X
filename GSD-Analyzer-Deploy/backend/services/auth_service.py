"""
Authentication service - password hashing, JWT tokens, FastAPI dependencies.
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import bcrypt

import config
from database import SessionLocal
from models.db_models import UserModel

# Bearer token scheme
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "exp": expire,
    }
    return jwt.encode(payload, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    expire = datetime.utcnow() + timedelta(days=config.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "exp": expire,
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


# --- DB lookup functions (synchronous, called via asyncio.to_thread) ---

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


def create_user(email: str, password: str, full_name: str, role: str = "analyst") -> UserModel:
    db = SessionLocal()
    try:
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
    finally:
        db.close()


def count_users() -> int:
    db = SessionLocal()
    try:
        return db.query(UserModel).count()
    finally:
        db.close()


def list_all_users() -> list:
    db = SessionLocal()
    try:
        rows = db.query(UserModel).order_by(UserModel.created_at.desc()).all()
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
    finally:
        db.close()


# --- FastAPI Dependencies ---

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")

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
