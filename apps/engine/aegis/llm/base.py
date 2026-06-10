"""LLM client abstraction. `LLMCallMeta` is mandatory on every request — it
powers observability tags for the real client and is the dispatch key for the
mock (which never parses prompt text to decide behavior)."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, Field

from aegis.core.types import Stage


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str


class ToolUseBlock(BaseModel):
    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict[str, Any]


class ToolResultBlock(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: str
    is_error: bool = False


ContentBlock = TextBlock | ToolUseBlock | ToolResultBlock


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: list[ContentBlock]

    @classmethod
    def user_text(cls, text: str) -> Message:
        return cls(role="user", content=[TextBlock(text=text)])


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class LLMCallMeta(BaseModel):
    agent_id: str
    stage: Stage
    ticker: str = ""
    as_of: date | None = None
    session_id: UUID | None = None
    experiment_id: str = ""
    seed: int = 42
    debate_key: str = ""  # budget bucketing (one per debate)


class LLMRequest(BaseModel):
    model: str
    system: str
    messages: list[Message]
    tools: list[ToolSpec] = Field(default_factory=list)
    temperature: float = 0.3
    max_tokens: int = 2048
    meta: LLMCallMeta


class LLMResponse(BaseModel):
    content: list[ContentBlock]
    stop_reason: str  # "end_turn" | "tool_use" | "max_tokens"
    usage: TokenUsage
    model: str

    @property
    def text(self) -> str:
        return "\n".join(b.text for b in self.content if isinstance(b, TextBlock))

    @property
    def tool_uses(self) -> list[ToolUseBlock]:
        return [b for b in self.content if isinstance(b, ToolUseBlock)]


class LLMClient(Protocol):
    async def complete(self, req: LLMRequest) -> LLMResponse: ...
