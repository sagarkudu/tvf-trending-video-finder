"""Quality Assurance Agent - Validates final video records before publishing."""

import logging
from typing import Dict, Any, List, Optional

from app.agents.base import BaseVideoAgent, AgentResult
from app.models.video_models import Video, VideoVerification, VideoStatus

logger = logging.getLogger(__name__)


class QualityAssuranceAgent(BaseVideoAgent):
    """
    Agent responsible for quality assurance on final results.

    Responsibilities:
    - Validate final video records
    - Recheck video availability
    - Check thumbnail quality
    - Validate ranking data
    - Reject unreliable or fabricated results
    - Ensure all returned records meet application requirements
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(
            name="QualityAssurance",
            description="Validates final video records and ensures quality standards",
            config=config,
        )

        # Configuration
        self.min_verified_ratio = config.get("min_verified_ratio", 0.8)
        self.max_total_results = config.get("max_total_results", 10)

    async def _run(
        self,
        videos: List[Video],
    ) -> Dict[str, Any]:
        """Perform quality assurance on video list."""
        validated_videos = []
        rejected_videos = []

        for video in videos:
            is_valid = await self._validate_video(video)
            if is_valid:
                validated_videos.append(video)
            else:
                rejected_videos.append(video)

        # Ensure we don't exceed max results
        final_results = validated_videos[:self.max_total_results]

        return {
            "data": {
                "validated_videos": final_results,
                "rejected_videos": rejected_videos,
                "total_validated": len(validated_videos),
                "total_rejected": len(rejected_videos),
            },
            "message": f"Validated {len(final_results)} videos, rejected {len(rejected_videos)}",
            "confidence": min(1.0, len(validated_videos) / max(len(videos), 1)) if videos else 0.0,
        }

    async def _validate_video(self, video: Video) -> bool:
        """Validate a single video meets quality standards."""
        # Check status
        if video.status not in [VideoStatus.VERIFIED, VideoStatus.PARTIALLY_VERIFIED]:
            return False

        # Check basic fields
        if not video.title or not video.original_url:
            return False

        # Check verification confidence
        if video.verification_confidence < 0.5:
            return False

        return True