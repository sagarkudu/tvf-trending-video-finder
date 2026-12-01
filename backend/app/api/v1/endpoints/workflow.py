"""Run the full eight-agent LangGraph discovery pipeline."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.orchestration.workflow import VideoDiscoveryWorkflow
from app.db.base import get_db
from app.models.source_provider_models import VideoInfo
from app.models.video_models import AIInsight
from app.services.discovery_service import persist_video

router = APIRouter()
class WorkflowRequest(BaseModel):
    keywords: Optional[list[str]] = None
    discovery_limit: int = Field(default=30, ge=1, le=100)

@router.post("/workflow/run")
async def run_workflow(payload: WorkflowRequest, db: Session = Depends(get_db)):
    try:
        result = await VideoDiscoveryWorkflow().execute(payload.model_dump())
        raw_videos = result.pop("raw_videos", [])
        persisted_ids = []
        for raw in raw_videos:
            try:
                row = persist_video(db, VideoInfo.model_validate(raw))
                if row:
                    persisted_ids.append(row.id)
            except Exception:
                continue
        insights = result.get("data", {}).get("insights", [])
        method = result.get("data", {}).get("insight_method", "rule_based")
        confidence = float(result.get("data", {}).get("insight_confidence", 0.55))
        for insight in insights:
            db.add(AIInsight(insight_type=f"workflow_{method}", title="Video discovery insight",
                             content=str(insight), confidence=confidence, related_videos=persisted_ids))
        if raw_videos or insights:
            db.commit()
        return result
    except ImportError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="LangGraph is not installed. Install backend requirements.") from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Workflow failed: {exc}") from exc
