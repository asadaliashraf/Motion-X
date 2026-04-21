"""
TMU Prediction endpoints - predict GSD motions and TMU for different pair pack sizes
"""
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from typing import List

from models.schemas import (
    TMUPredictionResponse, ExtractedReport, PredictedMotion, BillOfLabourMotion
)
from services.tmu_prediction_service import TMUPredictionService
from services.auth_service import get_current_user

router = APIRouter()

TMU_TO_SECONDS = 0.036


@router.post("/predict", response_model=TMUPredictionResponse)
async def predict_tmu(
    files: List[UploadFile] = File(...),
    target_pair_pack: int = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Upload GSD analysis PDFs and predict TMU for a target pair pack size."""
    if target_pair_pack < 1 or target_pair_pack > 50:
        raise HTTPException(400, "Pair pack size must be between 1 and 50")

    if not files:
        raise HTTPException(400, "At least one PDF file is required")

    for f in files:
        if not f.filename.lower().endswith('.pdf'):
            raise HTTPException(400, f"File '{f.filename}' is not a PDF")

    try:
        service = TMUPredictionService()

        # Read all PDF bytes
        pdf_files = []
        for f in files:
            pdf_bytes = await f.read()
            pdf_files.append((pdf_bytes, f.filename))

        # Single Gemini call: extract all PDFs + predict
        result = await service.extract_and_predict(pdf_files, target_pair_pack)
        print(f"[TMU Prediction] Done - {len(result.get('predicted_motions', []))} predicted motions")

        # Build source reports
        source_reports = []
        for report in result.get('source_reports', []):
            motions = [
                BillOfLabourMotion(
                    ln=m.get('ln', 0),
                    code=m.get('code', ''),
                    title=m.get('title', ''),
                    freq=m.get('freq', 1),
                    manual_tmu=m.get('manual_tmu', 0),
                    machine_tmu=m.get('machine_tmu', 0),
                    bundle_tmu=m.get('bundle_tmu', 0),
                )
                for m in report.get('motions', [])
            ]
            source_reports.append(ExtractedReport(
                operation_code=report.get('operation_code', ''),
                operation_title=report.get('operation_title', ''),
                description=report.get('description', ''),
                pair_pack_size=report.get('pair_pack_size', 0),
                total_manual_tmu=report.get('total_manual_tmu', 0),
                motions=motions,
            ))

        # Build predicted motions
        predicted_motions = []
        for m in result.get('predicted_motions', []):
            predicted_motions.append(PredictedMotion(
                ln=m.get('ln', 0),
                code=m.get('code', ''),
                title=m.get('title', ''),
                predicted_freq=m.get('predicted_freq', 1),
                manual_tmu_per_freq=m.get('manual_tmu_per_freq', 0),
                total_manual_tmu=m.get('total_manual_tmu', 0),
                freq_changed=m.get('freq_changed', False),
                reasoning=m.get('reasoning', ''),
            ))

        total_tmu = result.get('total_predicted_tmu', 0)
        if not total_tmu:
            total_tmu = sum(m.total_manual_tmu for m in predicted_motions)

        return TMUPredictionResponse(
            target_pair_pack=target_pair_pack,
            operation_title=source_reports[0].operation_title if source_reports else "",
            source_reports=source_reports,
            predicted_motions=predicted_motions,
            total_predicted_tmu=total_tmu,
            total_predicted_seconds=round(total_tmu * TMU_TO_SECONDS, 4),
            total_predicted_minutes=round(total_tmu * TMU_TO_SECONDS / 60, 6),
            confidence_notes=result.get('confidence_notes', ''),
        )

    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        print(f"[TMU Prediction] Error: {e}")
        raise HTTPException(500, f"Prediction failed: {str(e)}")
