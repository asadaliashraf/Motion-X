"""
Video upload, metadata, and streaming endpoints
"""
import os
import shutil
import tempfile
from fastapi import APIRouter, UploadFile, File, Header, Query, HTTPException, Depends
from fastapi.responses import FileResponse

import config
from models.schemas import VideoUploadResponse, VideoMetadataResponse
from services.session_manager import SessionManager
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_session_manager() -> SessionManager:
    from main import session_manager
    return session_manager


@router.post("/upload", response_model=VideoUploadResponse)
async def upload_video(
    file: UploadFile = File(...),
    x_session_id: str = Header(None),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Upload a video file for analysis"""
    sm = get_session_manager()

    # Create session if none provided
    if not x_session_id:
        session = sm.create_session()
        x_session_id = session.id
    else:
        session = sm.get_session(x_session_id)
        if not session:
            session = sm.create_session()
            x_session_id = session.id

    # Validate file type
    allowed_extensions = {'.mp4', '.avi', '.mov', '.mkv'}
    ext = os.path.splitext(file.filename or "video.mp4")[1].lower()
    if ext not in allowed_extensions:
        raise HTTPException(400, f"Unsupported file type: {ext}")

    # Save file
    video_filename = f"{x_session_id}{ext}"
    video_path = os.path.join(config.UPLOADS_FOLDER, video_filename)

    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    session.video_path = video_path

    # Get metadata
    from core.video_processor import VideoProcessor
    try:
        with VideoProcessor(video_path) as vp:
            meta = vp.get_metadata()
        session.video_metadata = meta
    except Exception as e:
        raise HTTPException(500, f"Error processing video: {str(e)}")

    # Persist video metadata to DB (run in thread to avoid blocking event loop)
    import asyncio
    from services.db_service import update_session_video
    try:
        await asyncio.to_thread(update_session_video, x_session_id, file.filename or "video.mp4", video_path, meta)
    except Exception as e:
        print(f"[DB] Warning: could not persist video metadata: {e}")

    return VideoUploadResponse(
        session_id=x_session_id,
        metadata=VideoMetadataResponse(
            fps=meta['fps'],
            frame_count=meta['frame_count'],
            duration_seconds=meta['duration_seconds'],
            width=meta.get('width', 0),
            height=meta.get('height', 0),
            resolution=meta['resolution']
        )
    )


@router.get("/metadata")
async def get_metadata(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get video metadata for current session"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if not session.video_metadata:
        raise HTTPException(404, "No video uploaded")

    meta = session.video_metadata
    return VideoMetadataResponse(
        fps=meta['fps'],
        frame_count=meta['frame_count'],
        duration_seconds=meta['duration_seconds'],
        width=meta.get('width', 0),
        height=meta.get('height', 0),
        resolution=meta['resolution']
    )


@router.get("/stream")
async def stream_video(session_id: str = Query(..., description="Session ID")):
    """Stream the uploaded video file (uses query param so <video> tags can access it)"""
    sm = get_session_manager()
    session = sm.get_session(session_id)
    if not session or not session.video_path:
        raise HTTPException(404, "No video found")
    if not os.path.exists(session.video_path):
        raise HTTPException(404, "Video file not found on disk")

    return FileResponse(
        session.video_path,
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes"}
    )
