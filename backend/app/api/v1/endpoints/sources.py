"""Discovery source status endpoint."""
from fastapi import APIRouter
from app.discovery.providers.registry import get_registry
router = APIRouter()

@router.get("/sources")
def get_sources():
    return get_registry().get_provider_status()
