"""Categories derived from real persisted discovery results."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.db.base import get_db
from app.models.video_models import Video
router = APIRouter()

@router.get("/categories", response_model=list[str])
def get_categories(db: Session = Depends(get_db)):
    return [row[0] for row in db.query(distinct(Video.category)).filter(Video.category.isnot(None)).order_by(Video.category).all()]
