"""
Authentication endpoints - register, login, refresh, logout, profile, admin user management.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends, Request, Response
from typing import List
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

from models.schemas import (
    RegisterRequest, LoginRequest, TokenResponse, RefreshRequest,
    UserResponse, UpdateProfileRequest, ChangePasswordRequest,
    AdminUpdateUserRequest,
)
from services.auth_service import (
    get_user_by_email, create_user_atomic, verify_password,
    create_access_token, create_refresh_token, decode_token,
    get_user_by_id, hash_password, update_user_profile,
    update_user_password, list_all_users, update_user_role,
    deactivate_user, get_current_user, require_role,
    revoke_token, is_token_revoked, validate_password_strength,
    purge_expired_revoked_tokens,
)
import config

logger = logging.getLogger(__name__)
router = APIRouter()

_SECURE_COOKIE = False  # Set True when running behind HTTPS in production


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    """Write tokens as HttpOnly cookies — not accessible by JavaScript."""
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=_SECURE_COOKIE,
        samesite="lax",
        max_age=config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=_SECURE_COOKIE,
        samesite="lax",
        max_age=config.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth/refresh",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/auth/refresh")


def _user_response(user) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at.isoformat() if user.created_at else "",
    )


@router.post("/register", response_model=TokenResponse)
@limiter.limit("5/minute")
async def register(request: Request, response: Response, req: RegisterRequest):
    """Register a new user. First user automatically becomes admin."""
    try:
        validate_password_strength(req.password)
    except ValueError as e:
        raise HTTPException(400, str(e))

    existing = await asyncio.to_thread(get_user_by_email, req.email.lower().strip())
    if existing:
        raise HTTPException(400, "Registration failed. Please check your details.")

    try:
        user = await asyncio.to_thread(
            create_user_atomic, req.email, req.password, req.full_name
        )
    except Exception:
        raise HTTPException(400, "Registration failed. Email may already be in use.")

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)
    _set_auth_cookies(response, access_token, refresh_token)
    logger.info("user_registered user_id=%s role=%s ip=%s", user.id, user.role, request.client.host)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_user_response(user),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(request: Request, response: Response, req: LoginRequest):
    """Authenticate with email and password."""
    user = await asyncio.to_thread(get_user_by_email, req.email.lower().strip())
    dummy_hash = "$2b$12$KIXBp.kCqzK5jWLHHTy3QeXFsPFv7b0G84n.f9pXVZ0PV1mTX.6Km"
    pwd_ok = verify_password(req.password, user.password_hash if user else dummy_hash)

    if not user or not pwd_ok:
        logger.warning("login_failed email=%s ip=%s", req.email, request.client.host)
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(403, "Account deactivated")

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)
    _set_auth_cookies(response, access_token, refresh_token)
    logger.info("login_success user_id=%s ip=%s", user.id, request.client.host)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_user_response(user),
    )


@router.post("/logout")
async def logout(response: Response, current_user: dict = Depends(get_current_user)):
    """Revoke the current access token and clear auth cookies."""
    jti = current_user.get("jti")
    if jti:
        expires_at = datetime.utcnow() + timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
        await asyncio.to_thread(revoke_token, jti, expires_at)
        await asyncio.to_thread(purge_expired_revoked_tokens)
    _clear_auth_cookies(response)
    logger.info("logout user_id=%s", current_user["id"])
    return {"status": "ok", "message": "Logged out"}


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("20/minute")
async def refresh(request: Request, response: Response, req: RefreshRequest):
    """Get a new access token using a refresh token."""
    payload = decode_token(req.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(401, "Invalid refresh token")

    jti = payload.get("jti")
    if jti and await asyncio.to_thread(is_token_revoked, jti):
        raise HTTPException(401, "Refresh token has been revoked")

    user_id = int(payload["sub"])
    user = await asyncio.to_thread(get_user_by_id, user_id)
    if not user:
        raise HTTPException(401, "User not found")
    if not user.is_active:
        raise HTTPException(403, "Account deactivated")

    # Rotate: revoke old refresh token, issue new pair
    if jti:
        from datetime import datetime, timedelta
        expires_at = datetime.utcnow() + timedelta(days=config.REFRESH_TOKEN_EXPIRE_DAYS)
        await asyncio.to_thread(revoke_token, jti, expires_at)

    access_token = create_access_token(user.id, user.role)
    new_refresh_token = create_refresh_token(user.id)
    _set_auth_cookies(response, access_token, new_refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        user=_user_response(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Get current authenticated user profile."""
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        full_name=current_user["full_name"],
        role=current_user["role"],
        is_active=True,
        created_at="",
    )


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    req: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user),
):
    """Update current user's name and email."""
    if req.email.lower().strip() != current_user["email"]:
        existing = await asyncio.to_thread(get_user_by_email, req.email.lower().strip())
        if existing:
            raise HTTPException(400, "Email already in use")

    success = await asyncio.to_thread(
        update_user_profile, current_user["id"], req.full_name, req.email
    )
    if not success:
        raise HTTPException(404, "User not found")

    logger.info("profile_updated user_id=%s", current_user["id"])
    return UserResponse(
        id=current_user["id"],
        email=req.email.lower().strip(),
        full_name=req.full_name.strip(),
        role=current_user["role"],
        is_active=True,
        created_at="",
    )


@router.put("/password")
async def change_password(
    req: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    """Change current user's password."""
    try:
        validate_password_strength(req.new_password)
    except ValueError as e:
        raise HTTPException(400, str(e))

    user = await asyncio.to_thread(get_user_by_id, current_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    if not verify_password(req.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")

    new_hash = hash_password(req.new_password)
    await asyncio.to_thread(update_user_password, current_user["id"], new_hash)
    logger.info("password_changed user_id=%s", current_user["id"])
    return {"status": "ok", "message": "Password updated"}


# ─── Admin User Management ────────────────────────────────────────────────────

@router.get("/users", response_model=List[UserResponse])
async def admin_list_users(
    limit: int = 100,
    offset: int = 0,
    current_user: dict = Depends(require_role(["admin"])),
):
    """List users with pagination (admin only)."""
    limit = min(limit, 200)
    users = await asyncio.to_thread(list_all_users, limit, offset)
    return [UserResponse(**u) for u in users]


@router.put("/users/{user_id}")
async def admin_update_user(
    user_id: int,
    req: AdminUpdateUserRequest,
    current_user: dict = Depends(require_role(["admin"])),
):
    """Admin: update user role or active status."""
    if user_id == current_user["id"] and req.role and req.role != "admin":
        raise HTTPException(400, "Cannot demote yourself")
    if user_id == current_user["id"] and req.is_active is False:
        raise HTTPException(400, "Cannot deactivate yourself")

    if req.role:
        if req.role not in ("admin", "analyst", "viewer"):
            raise HTTPException(400, "Invalid role")
        await asyncio.to_thread(update_user_role, user_id, req.role)

    if req.is_active is not None:
        await asyncio.to_thread(deactivate_user, user_id, req.is_active)

    logger.info("admin_updated_user admin=%s target=%s", current_user["id"], user_id)
    return {"status": "ok", "message": "User updated"}
