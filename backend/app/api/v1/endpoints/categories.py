"""Video categories endpoints."""

from fastapi import APIRouter
from typing import List

from app.models.video_models import Category

router = APIRouter()


@router.get("/categories", response_model=List[str])
async def get_categories():
    """Get all available video categories."""
    return [category.value for category in Category]