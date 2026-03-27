"""
Motion X - FastAPI Backend
"""
import os
import sys

# Ensure backend and core directories are on the path for imports
_backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _backend_dir)
sys.path.insert(0, os.path.join(_backend_dir, "core"))

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import config
from services.session_manager import SessionManager
from services.analysis_service import AnalysisService

# Create shared state
session_manager = SessionManager()
analysis_service = AnalysisService(session_manager)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    os.makedirs(config.UPLOADS_FOLDER, exist_ok=True)
    os.makedirs(config.OUTPUTS_FOLDER, exist_ok=True)
    app.state.session_manager = session_manager
    app.state.analysis_service = analysis_service
    # Ensure database exists, then create tables
    from database import ensure_database_exists, init_db
    ensure_database_exists()
    init_db()
    yield
    # Shutdown - nothing to clean up


app = FastAPI(
    title="Motion X API",
    version="2.0.0",
    description="AI-powered analysis of sock packing operations using GSD motion codes",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import and mount routers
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


# Session endpoint
from fastapi import Depends
from models.schemas import SessionResponse
from services.auth_service import get_current_user

@app.post("/api/session", response_model=SessionResponse)
async def create_session(current_user: dict = Depends(get_current_user)):
    """Create a new analysis session tied to the authenticated user"""
    import asyncio
    session = session_manager.create_session()
    session.user_id = current_user["id"]
    # Persist to DB (run in thread to avoid blocking event loop)
    from services.db_service import create_session_record
    try:
        await asyncio.to_thread(create_session_record, session.id, current_user["id"])
    except Exception as e:
        print(f"[DB] Warning: could not persist session: {e}")
    return SessionResponse(session_id=session.id)


# WebSocket for real-time progress updates
@app.websocket("/api/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    session = session_manager.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return

    await websocket.accept()
    analysis_service.register_websocket(session_id, websocket)

    try:
        while True:
            # Keep connection alive, listen for client messages
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        analysis_service.unregister_websocket(session_id, websocket)


# Health check
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "provider": config.API_PROVIDER, "model": config.GEMINI_MODEL if config.API_PROVIDER == "gemini" else config.GROQ_MODEL}


# Serve static files (uploads and outputs) for video streaming
app.mount("/files/uploads", StaticFiles(directory=config.UPLOADS_FOLDER), name="uploads")
app.mount("/files/outputs", StaticFiles(directory=config.OUTPUTS_FOLDER), name="outputs")

# Serve React frontend (production build)
from fastapi.responses import FileResponse

_frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(_frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(_frontend_dist, "assets")), name="frontend-assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Serve React app for all non-API routes"""
        file_path = os.path.join(_frontend_dist, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(_frontend_dist, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=config.BACKEND_HOST, port=config.BACKEND_PORT, reload=True)
