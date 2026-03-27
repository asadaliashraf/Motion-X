"""
Authentication endpoints - register, login, refresh, profile, admin user management.
"""
import asyncio
from fastapi import APIRouter, HTTPException, Depends
from typing import List

from models.schemas import (
    RegisterRequest, LoginRequest, TokenResponse, RefreshRequest,
    UserResponse, UpdateProfileRequest, ChangePasswordRequest,
    AdminUpdateUserRequest,
)
from services.auth_service import (
    get_user_by_email, create_user, count_users, verify_password,
    create_access_token, create_refresh_token, decode_token,
    get_user_by_id, hash_password, update_user_profile,
    update_user_password, list_all_users, update_user_role,
    deactivate_user, get_current_user, require_role,
)

router = APIRouter()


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
async def register(req: RegisterRequest):
    """Register a new user. First user automatically becomes admin."""
    existing = await asyncio.to_thread(get_user_by_email, req.email.lower().strip())
    if existing:
        raise HTTPException(400, "Email already registered")

    user_count = await asyncio.to_thread(count_users)
    role = "admin" if user_count == 0 else "analyst"

    user = await asyncio.to_thread(create_user, req.email, req.password, req.full_name, role)

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_user_response(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    """Authenticate with email and password."""
    user = await asyncio.to_thread(get_user_by_email, req.email.lower().strip())
    if not user:
        raise HTTPException(401, "Invalid email or password")
    if not verify_password(req.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(403, "Account deactivated")

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_user_response(user),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(req: RefreshRequest):
    """Get a new access token using a refresh token."""
    payload = decode_token(req.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(401, "Invalid refresh token")

    user_id = int(payload["sub"])
    user = await asyncio.to_thread(get_user_by_id, user_id)
    if not user:
        raise HTTPException(401, "User not found")
    if not user.is_active:
        raise HTTPException(403, "Account deactivated")

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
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
    user = await asyncio.to_thread(get_user_by_id, current_user["id"])
    if not user:
        raise HTTPException(404, "User not found")
    if not verify_password(req.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")

    new_hash = hash_password(req.new_password)
    await asyncio.to_thread(update_user_password, current_user["id"], new_hash)

    return {"status": "ok", "message": "Password updated"}


# --- Admin User Management ---

@router.get("/users", response_model=List[UserResponse])
async def admin_list_users(current_user: dict = Depends(require_role(["admin"]))):
    """List all users (admin only)."""
    users = await asyncio.to_thread(list_all_users)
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

    return {"status": "ok", "message": "User updated"}
