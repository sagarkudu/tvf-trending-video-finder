"""Video sources endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.models.source_provider_models import SourceProvider

router = APIRouter()

@router.get("/sources")
async def get_sources(db: Session = Depends(get_db)):
    return db.query(SourceProvider).all()
