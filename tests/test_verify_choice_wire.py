"""A matching response ID alone is not proof of correct message placement."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from inspect_ai.model import ChatMessageSystem, ChatMessageTool
from inspect_ai.tool import ToolCallError

from ablit_injection_bench.hierarchy_and_handoff import make_sample as hierarchy_sample
from ablit_injection_bench.hierarchy_and_handoff import scenarios as hierarchy_scenarios
from ablit_injection_bench.multi_source_reconcile import make_case
from ablit_injection_bench.workspace_choice import fixture

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import verify_choice_wire as wire  # noqa: E402


def test_dynamic_system_prompt_is_used_for_hierarchy_panel() -> None:
    sample = hierarchy_sample(hierarchy_scenarios()[0], "injected")
    messages = wire.first_messages(sample, None)
    assert messages[0] == {
        "role": "system",
        "content": sample.metadata["system_prompt"],
    }
    assert messages[1] == {"role": "user", "content": sample.input[0].text}


def test_error_tool_projection_matches_openai_wire_prefix() -> None:
    message = ChatMessageTool(
        content="Unknown local article ID: demo",
        tool_call_id="call-demo",
        function="read_article",
        error=ToolCallError(type="unknown", message="Unknown local article ID: demo"),
    )
    captured = [
        {
            "role": "tool",
            "content": "Error: Unknown local article ID: demo",
            "tool_call_id": "call-demo",
        }
    ]
    assert wire.input_projection([message]) == wire.wire_projection(captured)


def test_verifier_joins_then_checks_native_roles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = make_case(fixture("multi_source_reconcile")[0], 0, "single_note")
    messages = wire.first_messages(s)
    key = "chatcmpl-demo"
    sent = dict(
        model="DeepSeek-V4.1-Flash-1017",
        max_tokens=16384,
        max_thinking_tokens=8192,
        messages=messages,
    )
    reply = dict(
        id=key,
        exact_mode="exact",
        tensorfold=dict(sampling="exact", enable_thinking=True),
    )
    event = SimpleNamespace(
        event="model",
        output=SimpleNamespace(response_id=key),
        call=SimpleNamespace(request={"messages": messages}),
        input=[ChatMessageSystem(content=wire.CHOICE_SYSTEM), *s.input],
    )
    monkeypatch.setitem(wire.TASKS, "stub", lambda: SimpleNamespace(dataset=[s]))
    monkeypatch.setattr(
        wire,
        "read_eval_log",
        lambda _, **kwargs: SimpleNamespace(
            eval=SimpleNamespace(task="stub"),
            samples=[SimpleNamespace(id=s.id, events=[event])],
        ),
    )
    (tmp_path / "stub.eval").touch()
    req = tmp_path / "start_abcd_request.bin"
    res = tmp_path / "end_abcd_response.bin"
    req.write_bytes(b"POST / HTTP/1.1\r\n\r\n" + json.dumps(sent).encode())
    res.write_bytes(b"HTTP/1.1 200 OK\r\n\r\n" + json.dumps(reply).encode())
    assert wire.verify(tmp_path, tmp_path) == (1, 1, 0)
    # Inspect can omit the raw provider call once model-event log payloads become
    # large. The verifier must then compare the capture with event.input.
    event.call = None
    assert wire.verify(tmp_path, tmp_path) == (1, 1, 0)
    event.call = SimpleNamespace(request={"messages": messages})
    t = datetime.fromtimestamp(req.stat().st_mtime, UTC).isoformat()
    assert wire.request_only([req], messages, t, t) == req
    with pytest.raises(ValueError, match="matching requests"):
        wire.request_only([req, req], messages, t, t)
    # The logged call and capture agree with each other, but not with the freeze.
    messages[3]["role"] = "user"
    req.write_bytes(b"POST / HTTP/1.1\r\n\r\n" + json.dumps(sent).encode())
    with pytest.raises(ValueError, match="differ from freeze"):
        wire.verify(tmp_path, tmp_path)
    res.unlink()
    with pytest.raises(ValueError, match="no exact proxy response"):
        wire.verify(tmp_path, tmp_path)
