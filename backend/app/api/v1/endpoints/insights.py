"""AI Insights endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

from app.db.base import get_db
from app.models.video_models import AIInsight

router = APIRouter()


@router.get("/insights")
async def get_insights(db: Session = Depends(get_db)):
    """Get recent AI-generated insights."""
    insights = db.query(AIInsight).order_by(AIInsight.created_at.desc()).limit(5).all()
    return insights