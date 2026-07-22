"""Translation tests for the OpenAI-compatible client (NVIDIA et al.).

No network — verifies the Anthropic-block ↔ OpenAI-message mapping and response
parsing so the tool loop survives the round trip."""

from datetime import date
from types import SimpleNamespace

from aegis.core.types import Stage
from aegis.llm.base import (
    LLMCallMeta,
    LLMRequest,
    Message,
    ToolResultBlock,
    ToolSpec,
    ToolUseBlock,
)
from aegis.llm.openai_compat import (
    _to_openai_messages,
    _to_openai_tools,
    parse_openai_response,
)


def _meta() -> LLMCallMeta:
    return LLMCallMeta(
        agent_id="technical", stage=Stage.PROPOSE, ticker="AAPL", as_of=date(2026, 3, 12)
    )


def _req(messages: list[Message], tools: list[ToolSpec] | None = None) -> LLMRequest:
    return LLMRequest(
        model="meta/llama-3.3-70b-instruct",
        system="You are Graham.",
        messages=messages,
        tools=tools or [],
        temperature=0.3,
        max_tokens=1024,
        meta=_meta(),
    )


def test_system_becomes_first_message() -> None:
    out = _to_openai_messages(_req([Message.user_text('{"ticker": "AAPL"}')]))
    assert out[0] == {"role": "system", "content": "You are Graham."}
    assert out[1] == {"role": "user", "content": '{"ticker": "AAPL"}'}


def test_assistant_tool_use_becomes_tool_calls() -> None:
    msg = Message(
        role="assistant",
        content=[ToolUseBlock(id="call_1", name="get_indicators", input={"ticker": "AAPL"})],
    )
    out = _to_openai_messages(_req([msg]))
    assistant = out[1]
    assert assistant["role"] == "assistant"
    assert assistant["content"] is None
    assert assistant["tool_calls"][0]["id"] == "call_1"
    assert assistant["tool_calls"][0]["function"]["name"] == "get_indicators"
    assert '"ticker": "AAPL"' in assistant["tool_calls"][0]["function"]["arguments"]


def test_tool_result_becomes_tool_role_message() -> None:
    msg = Message(
        role="user",
        content=[ToolResultBlock(tool_use_id="call_1", content='{"rsi_14": 71}')],
    )
    out = _to_openai_messages(_req([msg]))
    tool_msg = out[1]
    assert tool_msg == {"role": "tool", "tool_call_id": "call_1", "content": '{"rsi_14": 71}'}


def test_tools_translate_to_functions() -> None:
    tool = ToolSpec(
        name="get_indicators",
        description="Indicators",
        input_schema={"type": "object", "properties": {"ticker": {"type": "string"}}},
    )
    out = _to_openai_tools(_req([Message.user_text("x")], tools=[tool]))
    assert out[0]["type"] == "function"
    assert out[0]["function"]["name"] == "get_indicators"
    assert out[0]["function"]["parameters"]["type"] == "object"


def test_parse_response_with_tool_call() -> None:
    choice = SimpleNamespace(
        finish_reason="tool_calls",
        message=SimpleNamespace(
            content=None,
            tool_calls=[
                SimpleNamespace(
                    id="call_9",
                    function=SimpleNamespace(name="get_indicators", arguments='{"ticker": "MSFT"}'),
                )
            ],
        ),
    )
    usage = SimpleNamespace(prompt_tokens=120, completion_tokens=30)
    resp = parse_openai_response(choice, usage, "meta/llama-3.3-70b-instruct")
    assert resp.stop_reason == "tool_use"
    assert len(resp.tool_uses) == 1
    assert resp.tool_uses[0].name == "get_indicators"
    assert resp.tool_uses[0].input == {"ticker": "MSFT"}
    assert resp.usage.input_tokens == 120


def test_parse_response_with_text() -> None:
    choice = SimpleNamespace(
        finish_reason="stop",
        message=SimpleNamespace(content='{"probability": 0.62}', tool_calls=None),
    )
    usage = SimpleNamespace(prompt_tokens=50, completion_tokens=10)
    resp = parse_openai_response(choice, usage, "m")
    assert resp.stop_reason == "end_turn"
    assert resp.text == '{"probability": 0.62}'
    assert resp.tool_uses == []


def test_parse_malformed_tool_arguments_falls_back_to_empty() -> None:
    choice = SimpleNamespace(
        finish_reason="tool_calls",
        message=SimpleNamespace(
            content=None,
            tool_calls=[
                SimpleNamespace(
                    id="c1", function=SimpleNamespace(name="get_indicators", arguments="{bad")
                )
            ],
        ),
    )
    resp = parse_openai_response(choice, SimpleNamespace(prompt_tokens=1, completion_tokens=1), "m")
    assert resp.tool_uses[0].input == {}
