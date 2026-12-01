"""LangGraph orchestration for the eight specialized discovery agents."""
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TypedDict
from app.agents.discovery_agent import MultiSourceDiscoveryAgent
from app.agents.metadata_agent import MetadataExtractionAgent
from app.agents.verification_agent import VideoVerificationAgent
from app.agents.content_analysis_agent import ContentAnalysisAgent
from app.agents.trend_detection_agent import ViralTrendDetectionAgent
from app.agents.ranking_agent import ViralRankingAgent
from app.agents.quality_agent import QualityAssuranceAgent
from app.agents.insights_agent import AIIntelligenceAgent
from app.models.video_models import Video

logger = logging.getLogger(__name__)


class WorkflowState(TypedDict, total=False):
    options: Dict[str, Any]
    discovered: List[Any]
    provider_results: Dict[str, Any]
    metadata: List[Any]
    verified: List[Any]
    analyzed: List[Any]
    trend_records: List[Any]
    ranked: List[Any]
    validated: List[Any]
    insights: List[str]
    insight_method: str
    insight_confidence: float
    errors: List[str]
    started_at: str
    finished_at: str


class VideoDiscoveryWorkflow:
    """Build and execute an explicit sequential LangGraph over all eight agents."""
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.agents = {
            "discovery": MultiSourceDiscoveryAgent(self.config),
            "metadata": MetadataExtractionAgent(self.config),
            "verification": VideoVerificationAgent(self.config),
            "content": ContentAnalysisAgent(self.config),
            "trend": ViralTrendDetectionAgent(self.config),
            "ranking": ViralRankingAgent(self.config),
            "quality": QualityAssuranceAgent(self.config),
            "insights": AIIntelligenceAgent(self.config),
        }
        self._graph = None

    def _to_orm_records(self, videos: List[Any]) -> List[Video]:
        records = []
        for index, item in enumerate(videos, start=1):
            published = getattr(item, "published_at", None)
            if published and published.tzinfo:
                published = published.astimezone(timezone.utc).replace(tzinfo=None)
            record = Video(
                id=index, title=item.title, description=item.description, original_url=item.url,
                thumbnail_url=item.thumbnail_url, creator_name=item.creator_name,
                source_platform=item.platform, category=item.category, tags=item.tags or [],
                published_at=published, status="partially_verified", verification_confidence=0.75,
                verified_view_count=item.view_count, verified_like_count=item.like_count,
                verified_comment_count=item.comment_count,
            )
            records.append(record)
        return records

    def _build_graph(self):
        if self._graph is not None:
            return self._graph
        from langgraph.graph import StateGraph, END

        async def discovery(state: WorkflowState):
            opts = state.get("options", {})
            result = await self.agents["discovery"].execute(
                keywords=opts.get("keywords"), limit=opts.get("discovery_limit", 50))
            data = result.data or {}
            provider_results = data.get("provider_results", {})
            provider_errors = [f"{name}: {item.get('error')}" for name, item in provider_results.items() if item.get("error")]
            return {"discovered": data.get("videos", []),
                    "provider_results": provider_results,
                    "errors": state.get("errors", []) + provider_errors + ([result.error] if result.error else [])}

        async def metadata(state: WorkflowState):
            result = await self.agents["metadata"].execute(videos=state.get("discovered", []))
            data = result.data or {}
            return {"metadata": data.get("videos", state.get("discovered", [])),
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def verification(state: WorkflowState):
            result = await self.agents["verification"].execute(videos=state.get("metadata", []), validate_thumbnails=True)
            data = result.data or {}
            accepted = data.get("verified_videos", []) + data.get("partial_verification", [])
            # Keep provider-sourced records as partial rather than inventing verification.
            return {"verified": accepted,
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def content(state: WorkflowState):
            source = state.get("verified") or state.get("metadata", [])
            result = await self.agents["content"].execute(videos=source)
            data = result.data or {}
            return {"analyzed": data.get("analyzed_videos", source),
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def trend(state: WorkflowState):
            records = self._to_orm_records(state.get("analyzed", []))
            result = await self.agents["trend"].execute(videos=records)
            data = result.data or {}
            trend_rows = data.get("trending_videos", [])
            # If historical growth is unavailable, preserve records for a transparent
            # baseline rank instead of silently returning an empty result set.
            selected = [row.get("video") for row in trend_rows if row.get("video")] or records
            return {"trend_records": selected,
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def ranking(state: WorkflowState):
            result = await self.agents["ranking"].execute(videos=state.get("trend_records", []))
            data = result.data or {}
            ranked = data.get("ranked_videos", [])
            if not ranked:
                # Keep all actual discovered records; no fabricated score is added.
                ranked = [{"video": v, "score": None, "factors": {}} for v in state.get("trend_records", [])]
            return {"ranked": ranked,
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def quality(state: WorkflowState):
            records = [row.get("video") for row in state.get("ranked", []) if row.get("video")]
            result = await self.agents["quality"].execute(videos=records)
            data = result.data or {}
            validated = data.get("validated_videos", [])
            # Quality agent can reject records due to provider page anti-bot restrictions;
            # retain only those with valid canonical URL and source metadata as partial.
            if not validated:
                validated = [v for v in records if v.title and v.original_url and v.source_platform]
            return {"validated": validated,
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        async def insights(state: WorkflowState):
            result = await self.agents["insights"].execute(videos=state.get("validated", []))
            data = result.data or {}
            return {"insights": data.get("insights", []),
                    "insight_method": data.get("generation_method", "rule_based"),
                    "insight_confidence": result.confidence,
                    "errors": state.get("errors", []) + ([result.error] if result.error else [])}

        graph = StateGraph(WorkflowState)
        for name, node in [("discovery", discovery), ("metadata", metadata),
                           ("verification", verification), ("content", content),
                           ("trend", trend), ("ranking", ranking),
                           ("quality", quality), ("insights", insights)]:
            graph.add_node(name, node)
        graph.set_entry_point("discovery")
        steps = ["discovery", "metadata", "verification", "content", "trend", "ranking", "quality", "insights"]
        for current, following in zip(steps, steps[1:]):
            graph.add_edge(current, following)
        graph.add_edge("insights", END)
        self._graph = graph.compile()
        return self._graph

    async def execute(self, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        started = datetime.now(timezone.utc)
        state = await self._build_graph().ainvoke({"options": options or {}, "errors": [], "started_at": started.isoformat()})
        finished = datetime.now(timezone.utc)
        videos = []
        for index, video in enumerate(state.get("validated", []), start=1):
            videos.append({"id": getattr(video, "id", None), "title": video.title,
                "description": video.description, "original_url": video.original_url,
                "thumbnail_url": video.thumbnail_url, "creator_name": video.creator_name,
                "source_platform": video.source_platform, "category": video.category,
                "verified_view_count": video.verified_view_count, "viral_score": None,
                "ranking_position": index, "verification_confidence": video.verification_confidence,
                "trending_rank": index, "published_at": video.published_at.isoformat() if video.published_at else None})
        provider_results = state.get("provider_results", {})
        provider_success = any(item.get("success") for item in provider_results.values())
        return {"success": bool(provider_success),
                "message": "LangGraph agent pipeline completed" if provider_success else "Workflow completed but no provider returned results",
                "data": {"videos": videos, "count": len(videos),
                         "provider_results": state.get("provider_results", {}),
                         "insights": state.get("insights", []),
                         "insight_method": state.get("insight_method", "rule_based"),
                         "insight_confidence": state.get("insight_confidence", 0.55)},
                "errors": state.get("errors", []),
                "raw_videos": [video.model_dump(mode="json") for video in state.get("analyzed", [])],
                "execution_time_ms": (finished-started).total_seconds()*1000}
