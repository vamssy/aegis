"""OpenAI-compatible LLM client (NVIDIA NIM, OpenRouter, Groq, local vLLM, ...).

NVIDIA's build.nvidia.com endpoint speaks the OpenAI chat-completions wire
format, so one client covers every OpenAI-compatible provider. It translates
Aegis's Anthropic-style content blocks (text / tool_use / tool_result) to and
from OpenAI's `tool_calls` + `role:"tool"` shape, preserving the agentic tool
loop the runner drives."""

from __future__ import annotations

import asyncio
import json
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

# NVIDIA's OpenAI-compatible base URL (build.nvidia.com API catalog).
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"


def _to_openai_messages(req: LLMRequest) -> list[dict[str, Any]]:
    """Aegis messages -> OpenAI chat messages. System becomes the first message;
    assistant tool_use blocks become `tool_calls`; user tool_result blocks each
    become a separate `role:"tool"` message."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": req.system}]
    for m in req.messages:
        if m.role == "assistant":
            text_parts: list[str] = []
            tool_calls: list[dict[str, Any]] = []
            for block in m.content:
                if isinstance(block, TextBlock):
                    text_parts.append(block.text)
                elif isinstance(block, ToolUseBlock):
                    tool_calls.append(
                        {
                            "id": block.id,
                            "type": "function",
                            "function": {
                                "name": block.name,
                                "arguments": json.dumps(block.input),
                            },
                        }
                    )
            assistant: dict[str, Any] = {"role": "assistant"}
            if tool_calls:
                # Mistral (and some other NIMs) reject an assistant message with
                # BOTH content and tool_calls — the tool call is what drives the
                # loop, so drop any accompanying reasoning text.
                assistant["tool_calls"] = tool_calls
                assistant["content"] = None
            else:
                assistant["content"] = "\n".join(text_parts)
            messages.append(assistant)
        else:  # user turn: plain text and/or tool results
            tool_results = [b for b in m.content if isinstance(b, ToolResultBlock)]
            text_blocks = [b for b in m.content if isinstance(b, TextBlock)]
            if tool_results:
                for tr in tool_results:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tr.tool_use_id,
                            "content": tr.content,
                        }
                    )
            if text_blocks:
                messages.append({"role": "user", "content": "\n".join(b.text for b in text_blocks)})
    return messages


def _to_openai_tools(req: LLMRequest) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.input_schema,
            },
        }
        for t in req.tools
    ]


_FINISH_REASON_MAP = {
    "tool_calls": "tool_use",
    "stop": "end_turn",
    "length": "max_tokens",
}


def parse_openai_response(choice: Any, usage: Any, model: str) -> LLMResponse:
    """Translate one OpenAI chat completion choice into an Aegis LLMResponse."""
    message = choice.message
    content: list[ContentBlock] = []
    if getattr(message, "content", None):
        content.append(TextBlock(text=message.content))
    for tc in getattr(message, "tool_calls", None) or []:
        try:
            args = json.loads(tc.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        content.append(ToolUseBlock(id=tc.id, name=tc.function.name, input=args))
    if not content:
        content.append(TextBlock(text=""))
    stop_reason = _FINISH_REASON_MAP.get(choice.finish_reason or "stop", "end_turn")
    return LLMResponse(
        content=content,
        stop_reason=stop_reason,
        usage=TokenUsage(
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        ),
        model=model,
    )


class OpenAICompatibleClient:
    """Any OpenAI chat-completions endpoint. Defaults to NVIDIA's base URL."""

    def __init__(
        self,
        api_key: str,
        base_url: str = NVIDIA_BASE_URL,
        max_retries: int = 6,
        timeout: float = 90.0,
        max_concurrency: int = 2,
    ) -> None:
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            max_retries=max_retries,  # SDK backs off on 429s (free tiers rate-limit)
            timeout=timeout,
        )
        # Global cap so the debate fan-out (3 analysts × K debates, each a tool
        # loop) doesn't burst past the free tier's rate limit.
        self._sem = asyncio.Semaphore(max_concurrency)

    async def complete(self, req: LLMRequest) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": req.model,
            "messages": _to_openai_messages(req),
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
        }
        if req.tools:
            kwargs["tools"] = _to_openai_tools(req)
        async with self._sem:
            resp = await self._client.chat.completions.create(**kwargs)
        return parse_openai_response(resp.choices[0], resp.usage, resp.model or req.model)
