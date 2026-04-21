"""
Export endpoints - JSON, CSV, Excel, PDF downloads
"""
import io
import os
from datetime import datetime
from fastapi import APIRouter, Header, Query, HTTPException, Depends
from fastapi.responses import StreamingResponse, FileResponse

import config
from models.schemas import AnnotationOptions, EfficiencySummaryResponse, EfficiencyMovement
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_services():
    from main import session_manager, analysis_service
    return session_manager, analysis_service


@router.get("/json")
async def export_json(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Export analysis as JSON"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")

    from core.gsd_matcher import export_analysis
    json_data = export_analysis(session.movements, "json")

    return StreamingResponse(
        io.BytesIO(json_data.encode()),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=gsd_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"}
    )


@router.get("/csv")
async def export_csv(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Export analysis as CSV"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")

    from core.gsd_matcher import export_analysis
    csv_data = export_analysis(session.movements, "csv")

    return StreamingResponse(
        io.BytesIO(csv_data.encode()),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=gsd_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"}
    )


@router.get("/excel")
async def export_excel(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Export analysis as Excel"""
    import pandas as pd
    from core.gsd_matcher import MovementMatcher

    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")

    movements = session.movements
    matcher = MovementMatcher()
    cycle_time = matcher.calculate_cycle_time(movements)

    df_data = []
    for m in movements:
        df_data.append({
            'Segment': m.segment_id,
            'Start Time (s)': m.start_time,
            'End Time (s)': m.end_time,
            'Duration (s)': m.duration,
            'GSD Code': m.assigned_code or '',
            'TMU': m.assigned_tmu,
            'Time (s)': round(m.assigned_tmu * config.TMU_TO_SECONDS, 3),
            'Confidence': m.confidence,
            'Status': m.status.value if hasattr(m.status, 'value') else str(m.status),
            'Description': m.movement_description,
            'Hand Usage': m.hand_usage
        })

    df = pd.DataFrame(df_data)
    summary_row = {
        'Segment': 'TOTAL', 'Start Time (s)': '', 'End Time (s)': '',
        'Duration (s)': '', 'GSD Code': '',
        'TMU': cycle_time['total_tmu'],
        'Time (s)': cycle_time['total_seconds'],
        'Confidence': '', 'Status': '', 'Description': '', 'Hand Usage': ''
    }
    df = pd.concat([df, pd.DataFrame([summary_row])], ignore_index=True)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Analysis', index=False)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=gsd_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"}
    )


@router.post("/pdf")
async def export_pdf(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Generate and download PDF report"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")

    from core.report_generator import generate_pdf_report

    try:
        pdf_bytes = generate_pdf_report(session.movements, session.video_metadata)

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=gsd_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"}
        )
    except Exception as e:
        raise HTTPException(500, f"PDF generation failed: {str(e)}")


# --- Annotated Video ---

@router.post("/annotate/generate")
async def generate_annotated_video(
    options: AnnotationOptions,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Generate annotated video"""
    sm, svc = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")
    if not session.video_path:
        raise HTTPException(400, "No video uploaded")

    try:
        await svc.generate_annotated_video(session, options.model_dump())
        return {"status": "complete", "message": "Annotated video ready"}
    except Exception as e:
        raise HTTPException(500, f"Annotation failed: {str(e)}")


@router.get("/annotate/stream")
async def stream_annotated_video(session_id: str = Query(..., description="Session ID")):
    """Stream the annotated video (uses query param so <video> tags can access it)"""
    sm, _ = get_services()
    session = sm.get_session(session_id)
    if not session or not session.annotated_video_path:
        raise HTTPException(404, "No annotated video")
    if not os.path.exists(session.annotated_video_path):
        raise HTTPException(404, "Annotated video file not found")

    return FileResponse(
        session.annotated_video_path,
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes"}
    )


@router.get("/annotate/efficiency", response_model=EfficiencySummaryResponse)
async def get_efficiency_summary(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get movement efficiency summary"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session or not session.movements:
        raise HTTPException(404, "No analysis data")

    from core.video_annotator import get_movement_efficiency_summary
    eff = get_movement_efficiency_summary(session.movements)

    inefficient = []
    for m in eff.get('inefficient_movements', []):
        inefficient.append(EfficiencyMovement(
            segment_id=m.get('segment_id', 0),
            code=m.get('code', ''),
            actual_time=m.get('actual_time', 0),
            gsd_time=m.get('gsd_time', 0),
            ratio=m.get('ratio', 0),
            time_lost=m.get('time_lost', 0)
        ))

    return EfficiencySummaryResponse(
        total_movements=eff.get('total_movements', 0),
        efficient_count=eff.get('efficient_count', 0),
        slow_count=eff.get('slow_count', 0),
        inefficient_count=eff.get('inefficient_count', 0),
        efficiency_percentage=eff.get('efficiency_percentage', 0),
        total_time_saved=eff.get('total_time_saved', 0),
        total_time_lost=eff.get('total_time_lost', 0),
        inefficient_movements=inefficient
    )
