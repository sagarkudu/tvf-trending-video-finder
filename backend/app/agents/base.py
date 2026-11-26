"""Base class for AI agents in the viral video platform."""

import logging
from typing import Dict, Any, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AgentResult(BaseModel):
    """Standard result format for all agents."""
    success: bool
    data: Optional[Any] = None
    message: Optional[str] = None
    confidence: float = 0.0
    error: Optional[str] = None
    execution_time_ms: float = 0.0


class BaseVideoAgent:
    """
    Base class for all video discovery agents.

    Each agent handles a specific stage of the video discovery pipeline:
    - Discovery: Find videos from multiple sources
    - Metadata: Extract video details
    - Verification: Validate video authenticity
    - Content: Analyze video content
    - Trend Detection: Identify viral growth patterns
    - Ranking: Calculate viral scores and rankings
    - Quality: Final quality assurance
    - Insights: Generate AI insights
    """

    def __init__(self, name: str, description: str, config: Optional[Dict[str, Any]] = None):
        """Initialize the agent."""
        self.name = name
        self.description = description
        self.config = config or {}
        self.status = "initialized"
        self._last_result: Optional[AgentResult] = None

    def update_status(self, status: str) -> None:
        """Update agent status."""
        self.status = status
        logger.debug(f"[{self.name}] Status: {status}")

    async def execute(self, *args, **kwargs) -> AgentResult:
        """Execute the agent's main task."""
        import time
        start_time = time.time()

        try:
            self.update_status("running")
            result = await self._run(*args, **kwargs)
            execution_time = (time.time() - start_time) * 1000

            return AgentResult(
                success=True,
                data=result.get("data") if isinstance(result, dict) else result,
                message=result.get("message", "Execution successful"),
                confidence=result.get("confidence", 1.0),
                execution_time_ms=execution_time,
            )
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            logger.error(f"[{self.name}] Error: {e}")
            return AgentResult(
                success=False,
                message="Execution failed",
                error=str(e),
                execution_time_ms=execution_time,
            )
        finally:
            self.update_status("idle")

    async def _run(self, *args, **kwargs) -> Dict[str, Any]:
        """Override this method in subclasses."""
        raise NotImplementedError("Subclasses must implement _run method")

    def get_last_result(self) -> Optional[AgentResult]:
        """Get the last execution result."""
        return self._last_result

    def __repr__(self) -> str:
        return f"<Agent {self.name} status={self.status}>"