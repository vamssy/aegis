"""Langfuse tracing shim (FR-OPS-3): a decorating LLM client that emits one
generation per call, tagged with agent/stage/ticker/prompt metadata. Import-safe
no-op when langfuse isn't installed or keys are absent."""

from __future__ import annotations

import structlog

from aegis.llm.base import LLMClient, LLMRequest, LLMResponse
from aegis.settings import Settings

log = structlog.get_logger()


class TracedLLMClient:
    def __init__(self, inner: LLMClient, settings: Settings) -> None:
        self._inner = inner
        self._langfuse = None
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            try:
                from langfuse import Langfuse

                self._langfuse = Langfuse(
                    public_key=settings.langfuse_public_key,
                    secret_key=settings.langfuse_secret_key,
                    host=settings.langfuse_host or "https://cloud.langfuse.com",
                )
            except ImportError:
                log.info("langfuse_not_installed_tracing_disabled")

    async def complete(self, req: LLMRequest) -> LLMResponse:
        resp = await self._inner.complete(req)
        if self._langfuse is not None:
            try:
                self._langfuse.generation(
                    name=f"{req.meta.agent_id}:{req.meta.stage.value}",
                    model=resp.model,
                    usage={
                        "input": resp.usage.input_tokens,
                        "output": resp.usage.output_tokens,
                    },
                    metadata={
                        "ticker": req.meta.ticker,
                        "as_of": str(req.meta.as_of),
                        "experiment_id": req.meta.experiment_id,
                        "session_id": str(req.meta.session_id),
                    },
                )
            except Exception as exc:
                log.warning("langfuse_emit_failed", error=str(exc))
        return resp


def maybe_traced(client: LLMClient, settings: Settings) -> LLMClient:
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        return TracedLLMClient(client, settings)
    return client
