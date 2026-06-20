"""Claude Agent SDK harness adapter."""

from __future__ import annotations

import logging
from typing import Any

from agent_harness_suite.config import Settings
from agent_harness_suite.harnesses.base import AgentResult, HarnessAdapter

logger = logging.getLogger(__name__)


class ClaudeHarness(HarnessAdapter):
    """Harness adapter for Claude via the Anthropic SDK."""

    DEFAULT_MAX_TOKENS = 2048

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self._model = settings.claude.model
        self._api_key = settings.anthropic_api_key
        self._client: Any = None

    @property
    def name(self) -> str:
        return "claude"

    def _ensure_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import anthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic package is required for the Claude harness. "
                "Install with: pip install -e '.[claude]'"
            ) from exc
        if not self._api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set — add it to .env or export it."
            )
        self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    async def invoke(self, prompt: str, context: dict[str, Any] | None = None) -> AgentResult:
        """Send a single prompt to Claude and return the text plus token usage."""
        import asyncio

        client = self._ensure_client()
        phase = (context or {}).get("phase", "unknown")
        logger.debug("claude.invoke phase=%s model=%s prompt_chars=%d",
                     phase, self._model, len(prompt))

        def _call() -> Any:
            return client.messages.create(
                model=self._model,
                max_tokens=self.DEFAULT_MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
            )

        message = await asyncio.to_thread(_call)

        text_parts: list[str] = []
        for block in message.content:
            text = getattr(block, "text", None)
            if text:
                text_parts.append(text)
        output = "".join(text_parts)

        usage = getattr(message, "usage", None)
        input_tokens = getattr(usage, "input_tokens", 0) or 0
        output_tokens = getattr(usage, "output_tokens", 0) or 0

        return AgentResult(
            output=output,
            total_tokens=input_tokens + output_tokens,
            total_turns=1,
            spawned_agents=0,
            metadata={
                "phase": phase,
                "model": self._model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "stop_reason": getattr(message, "stop_reason", None),
            },
        )
