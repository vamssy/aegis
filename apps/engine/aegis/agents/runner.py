"""The agentic stage runner: one tool loop + one repair-retry path shared by
mock and real clients (FR-PRED-1 repair, FR-AGENT-2 tool caps)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, TypeVar

import structlog
from pydantic import BaseModel, ValidationError

from aegis.agents.tools import ToolRegistry
from aegis.core.errors import BudgetExceededError, ToolAccessError
from aegis.llm.base import (
    LLMCallMeta,
    LLMClient,
    LLMRequest,
    Message,
    TextBlock,
    TokenUsage,
    ToolResultBlock,
)
from aegis.llm.budget import CostTracker
from aegis.llm.mock import REPAIR_MARKER

log = structlog.get_logger()

T = TypeVar("T", bound=BaseModel)

_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Parse the model's final JSON: direct, fenced, or first balanced object."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fence = _JSON_FENCE.search(text)
    if fence:
        try:
            return json.loads(fence.group(1).strip())
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    if start >= 0:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise json.JSONDecodeError("no JSON object found", text, 0)


@dataclass
class StageResult[T]:
    output: T | None
    error: str | None = None
    tool_outputs: dict[str, Any] = field(default_factory=dict)
    usage: TokenUsage = field(default_factory=TokenUsage)
    repairs_used: int = 0


def _compact_validation_errors(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors()[:8]:
        loc = ".".join(str(p) for p in err["loc"])
        lines.append(f"- {loc}: {err['msg']}")
    return "\n".join(lines)


async def run_agent_stage[T: BaseModel](
    llm: LLMClient,
    meta: LLMCallMeta,
    model: str,
    system_prompt: str,
    user_payload: str,
    output_model: type[T],
    *,
    registry: ToolRegistry | None = None,
    tracker: CostTracker | None = None,
    temperature: float = 0.3,
    max_tool_calls: int = 6,
    max_repairs: int = 2,
    max_tokens: int = 2048,
) -> StageResult[T]:
    """Run one agent stage to a schema-validated output.

    Loop: LLM call -> execute tool_use blocks -> feed results back -> on final
    text, validate JSON against `output_model`; on failure re-prompt with the
    validation errors up to `max_repairs` times, then drop (FR-PRED-1).
    """
    messages: list[Message] = [Message.user_text(user_payload)]
    tools = registry.specs() if registry else []
    tool_outputs: dict[str, Any] = {}
    usage_total = TokenUsage()
    tool_calls = 0
    repairs = 0

    while True:
        if tracker is not None:
            tracker.check_and_reserve(meta)
        req = LLMRequest(
            model=model,
            system=system_prompt,
            messages=messages,
            tools=tools if tool_calls < max_tool_calls else [],
            temperature=temperature,
            max_tokens=max_tokens,
            meta=meta,
        )
        resp = await llm.complete(req)
        usage_total.input_tokens += resp.usage.input_tokens
        usage_total.output_tokens += resp.usage.output_tokens
        if tracker is not None:
            tracker.record(resp.model, resp.usage)

        if resp.tool_uses:
            messages.append(Message(role="assistant", content=resp.content))
            result_blocks: list[ToolResultBlock] = []
            for tu in resp.tool_uses:
                tool_calls += 1
                if tool_calls > max_tool_calls or registry is None:
                    result_blocks.append(
                        ToolResultBlock(
                            tool_use_id=tu.id,
                            content="tool budget exhausted; produce your final JSON now",
                            is_error=True,
                        )
                    )
                    continue
                try:
                    result = registry.execute(tu.name, tu.input)
                    tool_outputs[tu.name] = result
                    result_blocks.append(
                        ToolResultBlock(tool_use_id=tu.id, content=json.dumps(result, default=str))
                    )
                except ToolAccessError as exc:
                    result_blocks.append(
                        ToolResultBlock(tool_use_id=tu.id, content=str(exc), is_error=True)
                    )
                except Exception as exc:  # tool runtime failure -> agent sees it, can adapt
                    log.warning("tool_failed", tool=tu.name, error=str(exc), agent=meta.agent_id)
                    result_blocks.append(
                        ToolResultBlock(
                            tool_use_id=tu.id, content=f"tool error: {exc}", is_error=True
                        )
                    )
            messages.append(Message(role="user", content=list(result_blocks)))
            continue

        # Final text turn
        text = resp.text
        try:
            data = extract_json(text)
            output = output_model.model_validate(data)
            return StageResult(
                output=output,
                tool_outputs=tool_outputs,
                usage=usage_total,
                repairs_used=repairs,
            )
        except (json.JSONDecodeError, ValidationError) as exc:
            repairs += 1
            if repairs > max_repairs:
                log.warning(
                    "stage_output_dropped",
                    agent=meta.agent_id,
                    stage=meta.stage.value,
                    ticker=meta.ticker,
                    error=str(exc)[:500],
                )
                return StageResult(
                    output=None,
                    error=f"schema repair exhausted after {max_repairs} retries: {exc}",
                    tool_outputs=tool_outputs,
                    usage=usage_total,
                    repairs_used=repairs,
                )
            detail = (
                _compact_validation_errors(exc)
                if isinstance(exc, ValidationError)
                else f"- invalid JSON: {exc}"
            )
            messages.append(Message(role="assistant", content=[TextBlock(text=text)]))
            messages.append(
                Message.user_text(
                    f"{REPAIR_MARKER} — your output failed schema validation:\n{detail}\n"
                    "Re-emit ONLY the corrected JSON object."
                )
            )


async def run_stage_with_budget_guard(*args: Any, **kwargs: Any) -> StageResult[Any]:
    """Convenience wrapper turning BudgetExceededError into a StageResult error."""
    try:
        return await run_agent_stage(*args, **kwargs)
    except BudgetExceededError as exc:
        return StageResult(output=None, error=f"budget: {exc}")
