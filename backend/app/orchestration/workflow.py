"""LangGraph workflow for orchestrating multi-agent video discovery."""

import logging
from typing import Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel

from app.agents.discovery_agent import MultiSourceDiscoveryAgent
from app.agents.metadata_agent import MetadataExtractionAgent
from app.agents.verification_agent import VideoVerificationAgent
from app.agents.content_analysis_agent import ContentAnalysisAgent
from app.agents.trend_detection_agent import ViralTrendDetectionAgent
from app.agents.ranking_agent import ViralRankingAgent
from app.agents.quality_agent import QualityAssuranceAgent
from app.agents.insights_agent import AIIntelligenceAgent
from app.agents.base import AgentResult

logger = logging.getLogger(__name__)


class WorkflowState(BaseModel):
    """Shared state for the video discovery workflow."""
    # Discovery results
    discovered_videos: list = []
    provider_results: Dict[str, Any] = {}

    # Metadata
    video_metadata: Dict[int, Dict[str, Any]] = {}

    # Verification results
    verified_videos: list = []
    verification_results: Dict[int, Dict[str, Any]] = {}

    # Content analysis
    analyzed_videos: list = []
    category_assignments: Dict[str, int] = {}

    # Trend detection
    trending_videos: list = []

    # Ranking
    ranked_videos: list = []

    # Quality assurance
    validated_videos: list = []

    # Insights
    daily_insights: list = []

    # Workflow metadata
    workflow_start: Optional[datetime] = None
    workflow_end: Optional[datetime] = None
    execution_summary: Dict[str, Any] = {}


class VideoDiscoveryWorkflow:
    """
    Multi-agent workflow for viral video discovery.

    Orchestrates 8 specialized agents through a complete discovery pipeline:
    1. Multi-Source Discovery Agent - Find videos
    2. Metadata Extraction Agent - Extract details
    3. Video Verification Agent - Verify authenticity
    4. Content Analysis Agent - Analyze content
    5. Viral Trend Detection Agent - Detect trends
    6. Viral Ranking Agent - Calculate scores
    7. Quality Assurance Agent - Validate results
    8. AI Intelligence Agent - Generate insights
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the workflow with all agents."""
        self.config = config or {}

        # Initialize agents
        self.discovery_agent = MultiSourceDiscoveryAgent(config)
        self.metadata_agent = MetadataExtractionAgent(config)
        self.verification_agent = VideoVerificationAgent(config)
        self.content_agent = ContentAnalysisAgent(config)
        self.trend_agent = ViralTrendDetectionAgent(config)
        self.ranking_agent = ViralRankingAgent(config)
        self.quality_agent = QualityAssuranceAgent(config)
        self.insights_agent = AIIntelligenceAgent(config)

        # Workflow state
        self.state = WorkflowState()

    async def execute(self, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute the complete video discovery workflow."""
        options = options or {}

        self.state.workflow_start = datetime.utcnow()

        logger.info("Starting video discovery workflow")

        # Step 1: Multi-Source Discovery
        discovery_result = await self._run_discovery(options)
        if not discovery_result.success:
            return self._build_result(success=False, message=f"Discovery failed: {discovery_result.error}")

        self.state.discovered_videos = discovery_result.data.get("videos", [])
        self.state.provider_results = discovery_result.data.get("provider_results", {})

        # Step 2: Metadata Extraction
        metadata_result = await self._run_metadata_extraction()
        self.state.video_metadata = metadata_result.data

        # Step 3: Video Verification
        verification_result = await self._run_verification()
        self.state.verified_videos = verification_result.data.get("verified_videos", [])

        # Step 4: Content Analysis
        analysis_result = await self._run_content_analysis()
        self.state.analyzed_videos = analysis_result.data.get("analyzed_videos", [])

        # Step 5: Trend Detection
        trend_result = await self._run_trend_detection()
        self.state.trending_videos = trend_result.data.get("trending_videos", [])

        # Step 6: Viral Ranking
        ranking_result = await self._run_ranking()
        self.state.ranked_videos = ranking_result.data.get("ranked_videos", [])

        # Step 7: Quality Assurance
        quality_result = await self._run_quality_assurance()
        self.state.validated_videos = quality_result.data.get("validated_videos", [])

        # Step 8: AI Insights
        insights_result = await self._run_insights()
        self.state.daily_insights = insights_result.data.get("insights", [])

        self.state.workflow_end = datetime.utcnow()

        logger.info(f"Workflow completed in {(self.state.workflow_end - self.state.workflow_start).total_seconds()}s")

        return self._build_result(
            success=True,
            message="Workflow completed successfully",
            data={
                "top_videos": self.state.validated_videos[:10],
                "count": len(self.state.validated_videos),
                "provider_results": self.state.provider_results,
            }
        )

    async def _run_discovery(self, options: Dict[str, Any]) -> AgentResult:
        """Run the discovery agent."""
        return await self.discovery_agent.execute(
            keywords=options.get("keywords"),
            limit=options.get("discovery_limit", 100),
        )

    async def _run_metadata_extraction(self) -> AgentResult:
        """Run the metadata extraction agent."""
        return await self.metadata_agent.execute(
            videos=self.state.discovered_videos,
        )

    async def _run_verification(self) -> AgentResult:
        """Run the verification agent."""
        return await self.verification_agent.execute(
            videos=self.state.discovered_videos,
            validate_thumbnails=True,
        )

    async def _run_content_analysis(self) -> AgentResult:
        """Run the content analysis agent."""
        return await self.content_agent.execute(
            videos=self.state.verified_videos,
        )

    async def _run_trend_detection(self) -> AgentResult:
        """Run the trend detection agent."""
        return await self.trend_agent.execute(
            videos=self.state.analyzed_videos,
        )

    async def _run_ranking(self) -> AgentResult:
        """Run the ranking agent."""
        return await self.ranking_agent.execute(
            videos=self.state.trending_videos,
        )

    async def _run_quality_assurance(self) -> AgentResult:
        """Run the quality assurance agent."""
        return await self.quality_agent.execute(
            videos=self.state.validated_videos or self.state.ranked_videos,
        )

    async def _run_insights(self) -> AgentResult:
        """Run the insights agent."""
        return await self.insights_agent.execute(
            videos=self.state.validated_videos,
        )

    def _build_result(self, success: bool, message: str, data: Optional[Dict] = None, error: Optional[str] = None) -> Dict[str, Any]:
        """Build the final workflow result."""
        return {
            "success": success,
            "message": message,
            "data": data,
            "error": error,
            "execution_time_ms": (
                (self.state.workflow_end - self.state.workflow_start).total_seconds() * 1000
                if self.state.workflow_start else 0
            ),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def get_state(self) -> WorkflowState:
        """Get the current workflow state."""
        return self.state

    def reset_state(self) -> None:
        """Reset the workflow state."""
        self.state = WorkflowState()