"""
Motion X - FastAPI Backend
"""
import logging
import os
import sys

_backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _backend_dir)
sys.path.insert(0, os.path.join(_backend_dir, "core"))

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import config
from services.session_manager import SessionManager
from services.analysis_service import AnalysisService
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

session_manager = SessionManager()
analysis_service = AnalysisService(session_manager)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(config.UPLOADS_FOLDER, exist_ok=True)
    os.makedirs(config.OUTPUTS_FOLDER, exist_ok=True)
    app.state.session_manager = session_manager
    app.state.analysis_service = analysis_service
    from database import ensure_database_exists, init_db
    ensure_database_exists()
    init_db()

    if config.JWT_SECRET_KEY in ("change-this-to-a-random-secret-key-in-production", ""):
        logger.critical(
            "JWT_SECRET_KEY is using the default insecure value. "
            "Set a strong random secret in your .env file before deployment."
        )
    yield


app = FastAPI(
    title="Motion X API",
    version="2.0.0",
    description="AI-powered analysis of sock packing operations using GSD motion codes",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from routers import video, analysis, review, export, gsd, settings, history, auth, tmu_prediction

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(video.router, prefix="/api/video", tags=["video"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
app.include_router(review.router, prefix="/api/movements", tags=["movements"])
app.include_router(export.router, prefix="/api/export", tags=["export"])
app.include_router(gsd.router, prefix="/api/gsd", tags=["gsd"])
app.include_router(settings.router, prefix="/api/settings", tags=["settings"])
app.include_router(history.router, prefix="/api/history", tags=["history"])
app.include_router(tmu_prediction.router, prefix="/api/tmu-prediction", tags=["tmu-prediction"])


# ─── Session endpoint ─────────────────────────────────────────────────────────

from models.schemas import SessionResponse
from services.auth_service import get_current_user

@app.post("/api/session", response_model=SessionResponse)
async def create_session(current_user: dict = Depends(get_current_user)):
    """Create a new analysis session tied to the authenticated user."""
    import asyncio
    session = session_manager.create_session()
    session.user_id = current_user["id"]
    session_manager.register_user(session.id, current_user["id"])
    from services.db_service import create_session_record
    try:
        await asyncio.to_thread(create_session_record, session.id, current_user["id"])
    except Exception as e:
        logger.warning("could not persist session: %s", e)
    return SessionResponse(session_id=session.id)


# ─── WebSocket with JWT auth ──────────────────────────────────────────────────

@app.websocket("/api/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(None),
):
    """Real-time progress updates. Requires ?token=<access_token> query param."""
    # Validate JWT
    if not token:
        await websocket.close(code=4001, reason="Unauthorized: token required")
        return

    from services.auth_service import decode_token, is_token_revoked, get_user_by_id
    import asyncio
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=4001, reason="Unauthorized: invalid token type")
            return
        jti = payload.get("jti")
        if jti and await asyncio.to_thread(is_token_revoked, jti):
            await websocket.close(code=4001, reason="Unauthorized: token revoked")
            return
        ws_user_id = int(payload["sub"])
    except HTTPException:
        await websocket.close(code=4001, reason="Unauthorized: invalid token")
        return

    # Validate session ownership
    session = session_manager.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return
    if session.user_id != ws_user_id:
        await websocket.close(code=4003, reason="Forbidden: session belongs to another user")
        return

    await websocket.accept()
    analysis_service.register_websocket(session_id, websocket)
    logger.info("ws_connected session=%s user=%s", session_id, ws_user_id)

    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
            elif data == "cancel":
                session.cancel_event.set()
                logger.info("cancel requested session=%s user=%s", session_id, ws_user_id)
    except WebSocketDisconnect:
        # If analysis is still running when the client disconnects, cancel it
        # to prevent zombie tasks burning CPU and API credits indefinitely.
        if session.task_status == "running":
            session.cancel_event.set()
            logger.info("ws_disconnect triggered cancel session=%s user=%s", session_id, ws_user_id)
    finally:
        analysis_service.unregister_websocket(session_id, websocket)
        logger.info("ws_disconnected session=%s user=%s", session_id, ws_user_id)


# ─── Authenticated file serving (replaces unauthenticated StaticFiles mounts) ─

@app.get("/files/uploads/{filename}")
async def serve_upload(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    """Serve uploaded video — verifies the requesting user owns the session."""
    # Session ID is the filename prefix before the extension
    session_id = os.path.splitext(filename)[0]
    _assert_file_ownership(session_id, current_user["id"], current_user["role"])
    filepath = os.path.join(config.UPLOADS_FOLDER, filename)
    if not os.path.isfile(filepath):
        raise HTTPException(404, "File not found")
    return FileResponse(filepath)


@app.get("/files/outputs/{filename}")
async def serve_output(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    """Serve generated report/video — verifies ownership via DB lookup."""
    filepath = os.path.join(config.OUTPUTS_FOLDER, filename)
    if not os.path.isfile(filepath):
        raise HTTPException(404, "File not found")

    # Outputs are named with session_id prefix or contain it
    session_id = filename.split("_")[0] if "_" in filename else os.path.splitext(filename)[0]
    _assert_file_ownership(session_id, current_user["id"], current_user["role"])
    return FileResponse(filepath)


def _assert_file_ownership(session_id: str, user_id: int, role: str) -> None:
    """Raise 403 if the session does not belong to this user (admins bypass)."""
    if role == "admin":
        return
    from services.db_service import get_session_owner
    owner_id = get_session_owner(session_id)
    # Also check in-memory (active sessions not yet persisted)
    if owner_id is None:
        mem_session = session_manager.get_session(session_id)
        if mem_session:
            owner_id = mem_session.user_id
    if owner_id != user_id:
        raise HTTPException(403, "Forbidden: you do not own this resource")


# ─── Health check ─────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "provider": config.API_PROVIDER,
        "model": config.GEMINI_MODEL if config.API_PROVIDER == "gemini" else config.GROQ_MODEL,
    }


# ─── React frontend (production build) ───────────────────────────────────────

_frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(_frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(_frontend_dist, "assets")), name="frontend-assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = os.path.join(_frontend_dist, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(_frontend_dist, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=config.BACKEND_HOST, port=config.BACKEND_PORT, reload=True)
