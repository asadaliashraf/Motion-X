"""
GSD Database endpoints - search, browse, statistics
"""
from fastapi import APIRouter, Query, Depends
from typing import List, Optional

from models.schemas import GSDCodeResponse, GSDStatisticsResponse
from services.auth_service import get_current_user

router = APIRouter()


def get_db():
    from core.gsd_matcher import GSDDatabase
    return GSDDatabase()


def _safe_float(val) -> Optional[float]:
    """Safely convert a value to float, returning None for non-numeric strings."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _to_response(c: dict) -> GSDCodeResponse:
    return GSDCodeResponse(
        code=c.get('code') or '',
        description=c.get('description') or '',
        category=c.get('category') or '',
        time_tmu=_safe_float(c.get('time_tmu')) or 0,
        time_seconds=_safe_float(c.get('time_seconds')),
        distance_cm=_safe_float(c.get('distance_cm')),
        hand=c.get('hand'),
        difficulty=c.get('difficulty')
    )


@router.get("/codes", response_model=List[GSDCodeResponse])
async def get_codes(
    category: Optional[str] = Query(None, description="Filter by category"),
    current_user: dict = Depends(get_current_user)
):
    """Get all GSD codes, optionally filtered by category"""
    db = get_db()
    if category:
        codes = db.search(category=category)
    else:
        codes = db.get_all_codes()

    return [_to_response(c) for c in codes]


@router.get("/search", response_model=List[GSDCodeResponse])
async def search_codes(
    q: str = Query("", description="Search query"),
    category: Optional[str] = Query(None, description="Category filter"),
    current_user: dict = Depends(get_current_user)
):
    """Search GSD codes by query and/or category"""
    db = get_db()
    results = db.search(
        query=q,
        category=category if category and category != "All" else None
    )

    return [_to_response(c) for c in results[:50]]


@router.get("/categories")
async def get_categories(current_user: dict = Depends(get_current_user)):
    """Get all GSD code categories"""
    db = get_db()
    return {"categories": db.get_categories()}


@router.get("/statistics", response_model=GSDStatisticsResponse)
async def get_statistics(current_user: dict = Depends(get_current_user)):
    """Get GSD database statistics"""
    db = get_db()
    stats = db.get_statistics()
    return GSDStatisticsResponse(
        total_codes=stats['total_codes'],
        categories=stats['categories']
    )
