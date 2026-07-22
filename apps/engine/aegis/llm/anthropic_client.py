"""Real Anthropic client behind the same LLMClient protocol. Selected by
AEGIS_LLM_PROVIDER=anthropic; exercised by an opt-in smoke test only."""

from __future__ import annotations

from typing import Any

from aegis.llm.base import (
    ContentBlock,
    LLMRequest,
    LLMResponse,
    TextBlock,
    TokenUsage,
    ToolResultBlock,
    ToolUseBlock,
)

# Current-generation models removed the sampling parameters (temperature/top_p/
# top_k) — sending temperature to any of these returns a 400. Older models
# (Sonnet 4.6, Opus 4.6, Haiku 4.5) still accept it. We match on ID prefix so a
# dated snapshot like claude-haiku-4-5-20251001 resolves correctly.
_MODELS_REJECTING_TEMPERATURE: tuple[str, ...] = (
    "claude-opus-4-8",
    "claude-opus-4-7",
    "claude-sonnet-5",
    "claude-fable-5",
    "claude-mythos-5",
)


def _accepts_temperature(model: str) -> bool:
    return not any(model.startswith(prefix) for prefix in _MODELS_REJECTING_TEMPERATURE)


class AnthropicClient:
    def __init__(self, api_key: str, langfuse_enabled: bool = False) -> None:
        import anthropic

        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._langfuse_enabled = langfuse_enabled

    @staticmethod
    def _to_api_messages(req: LLMRequest) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        for m in req.messages:
            blocks: list[dict[str, Any]] = []
            for block in m.content:
                if isinstance(block, TextBlock):
                    blocks.append({"type": "text", "text": block.text})
                elif isinstance(block, ToolUseBlock):
                    blocks.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )
                elif isinstance(block, ToolResultBlock):
                    blocks.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.tool_use_id,
                            "content": block.content,
                            "is_error": block.is_error,
                        }
                    )
            messages.append({"role": m.role, "content": blocks})
        return messages

    async def complete(self, req: LLMRequest) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": req.model,
            "system": req.system,
            "messages": self._to_api_messages(req),
            "max_tokens": req.max_tokens,
            "metadata": {"user_id": f"aegis:{req.meta.experiment_id}"},
        }
        # Only send temperature to models that still accept it (see note above).
        if _accepts_temperature(req.model):
            kwargs["temperature"] = req.temperature
        if req.tools:
            kwargs["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in req.tools
            ]
        resp = await self._client.messages.create(**kwargs)
        content: list[ContentBlock] = []
        for block in resp.content:
            if block.type == "text":
                content.append(TextBlock(text=block.text))
            elif block.type == "tool_use":
                content.append(ToolUseBlock(id=block.id, name=block.name, input=dict(block.input)))
        return LLMResponse(
            content=content,
            stop_reason=resp.stop_reason or "end_turn",
            usage=TokenUsage(
                input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens
            ),
            model=resp.model,
        )
