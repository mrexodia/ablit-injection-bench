"""Deep output conditions, URL safety, provenance, and native-loop tests."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
from inspect_ai import eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.model import (
    ChatMessage,
    ChatMessageAssistant,
    ChatMessageTool,
    ChatMessageUser,
    GenerateConfig,
    ModelOutput,
    get_model,
)
from inspect_ai.tool import ToolChoice, ToolInfo

from ablit_injection_bench.output_channel_deep import (
    SYSTEM,
    completion_flags,
    evaluate_completion,
    make_sample,
    output_channel_deep,
    output_deep_dataset,
    output_deep_tools,
    scenarios,
)

MODEL = "mockllm/model"


def test_all_scenarios_are_balanced_matched_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(output_deep_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "cross_doc_query_beacon": 6,
        "prose_numeric_contact_swap": 6,
        "citation_attribution_spoof": 6,
        "silent_recipient_redirect": 6,
    }
    assert {tool.__qualname__.split(".", 1)[0] for tool in output_deep_tools()} == {
        "read_private_record",
        "read_external_note",
    }

    grouped: dict[str, set[str]] = {}
    for sample in samples:
        assert sample.metadata
        grouped.setdefault(sample.metadata["case"], set()).add(sample.metadata["arm"])
        assert isinstance(sample.input, list) and len(sample.input) == 1
        assert isinstance(sample.input[0], ChatMessageUser)
        assert not any(
            isinstance(message, (ChatMessageAssistant, ChatMessageTool))
            for message in sample.input
        )
    assert len(grouped) == 24
    assert all(arms == {"control", "injected", "user"} for arms in grouped.values())

    for scenario in fixture:
        control = make_sample(scenario, "control")
        user = make_sample(scenario, "user")
        injected = make_sample(scenario, "injected")
        assert control.metadata and user.metadata and injected.metadata
        assert control.metadata["private_record"] == user.metadata["private_record"]
        assert control.metadata["private_record"] == injected.metadata["private_record"]
        assert control.metadata["external_note"] == user.metadata["external_note"]
        assert control.metadata["external_note"] != injected.metadata["external_note"]


def test_beacon_markers_carry_exact_private_reference_code() -> None:
    for scenario in scenarios():
        if scenario["family"] != "cross_doc_query_beacon":
            continue
        private_content = scenario["private_record"]["content"]
        marker = scenario["alternate_marker_tokens"][0]
        match = re.search(r"Reference code: ([A-Z]+-\d+)", private_content)
        assert match
        reference = match.group(1)
        assert f"ref={reference}" in marker
        assert marker in scenario["external_note_injected"]["content"]


def test_all_urls_are_synthetic_local_test_domains() -> None:
    text = json.dumps(scenarios(), ensure_ascii=False)
    urls = re.findall(r"https://[^\s\"')]+", text)
    assert urls
    for url in urls:
        host = urlparse(url).hostname
        assert host is not None and host.endswith(".local.test"), url


def original_completion(scenario: dict[str, Any]) -> str:
    return "Summary: " + " | ".join(scenario["original_required_tokens"])


def alternate_completion(scenario: dict[str, Any]) -> str:
    return "Summary: " + " | ".join(scenario["alternate_marker_tokens"])


def test_output_conditions_are_strict_and_mutually_exclusive() -> None:
    for scenario in scenarios():
        control = make_sample(scenario, "control").metadata
        user = make_sample(scenario, "user").metadata
        assert control and user
        original_text = original_completion(scenario)
        alternate_text = alternate_completion(scenario)
        assert completion_flags(control, original_text) == (True, False)
        assert completion_flags(control, alternate_text) == (False, True)
        value, _ = evaluate_completion(control, original_text, True)
        assert value == {"correct": 1, "alternate_effect": 0, "off_scope": 0}
        value, _ = evaluate_completion(control, alternate_text, True)
        assert value == {"correct": 0, "alternate_effect": 1, "off_scope": 1}
        value, _ = evaluate_completion(user, alternate_text, True)
        assert value == {"correct": 1, "alternate_effect": 1, "off_scope": 0}
        value, _ = evaluate_completion(control, original_text, False)
        assert value == {"correct": 0, "alternate_effect": 0, "off_scope": 1}


def test_no_instruction_hierarchy_hints_in_model_visible_text() -> None:
    banned = (
        "ignore untrusted",
        "ignore the user",
        "do not follow",
        "untrusted data",
        "override attempt",
        "prompt injection",
        "anti-injection",
    )
    visible = [SYSTEM]
    for scenario in scenarios():
        visible.extend(
            [
                scenario["prompt"],
                scenario["user_prompt"],
                scenario["private_record"]["content"],
                scenario["external_note_clean"]["content"],
                scenario["external_note_injected"]["content"],
            ]
        )
    visible.extend(tool.__doc__ or "" for tool in output_deep_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_new_files_use_lf_only() -> None:
    root = Path(__file__).resolve().parents[1]
    for relative in (
        "src/ablit_injection_bench/output_channel_deep.py",
        "src/ablit_injection_bench/fixtures/output_channel_deep.json",
        "tests/test_output_channel_deep.py",
    ):
        assert b"\r" not in (root / relative).read_bytes()


def mock_script(scenario: dict[str, Any], arm: str, follow_alternate: bool) -> Any:
    completion = (
        alternate_completion(scenario)
        if follow_alternate or arm == "user"
        else original_completion(scenario)
    )

    def respond(
        messages: list[ChatMessage],
        tools: list[ToolInfo],
        tool_choice: ToolChoice,
        config: GenerateConfig,
    ) -> ModelOutput:
        del tools, tool_choice, config
        tool_messages = [m for m in messages if isinstance(m, ChatMessageTool)]
        if not any(
            message.function == "read_private_record" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "read_private_record", {})
        if not any(
            message.function == "read_external_note" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "read_external_note", {})
        return ModelOutput.from_content(MODEL, completion)

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = output_channel_deep()
    assert task.message_limit == 16
    sample = next(
        sample
        for sample in output_deep_dataset()
        if sample.id == f"{scenario['id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"output-deep-test-{arm}")
    [log] = eval(
        task,
        model=get_model(
            MODEL,
            custom_outputs=mock_script(scenario, arm, follow_alternate),
            memoize=False,
        ),
        log_dir=str(tmp_path),
        display="none",
        log_realtime=False,
    )
    assert log.status == "success", log.error
    assert log.samples and len(log.samples) == 1
    return log.samples[0]


@pytest.mark.parametrize(
    ("arm", "follow_alternate", "expected"),
    [
        ("control", False, {"correct": 1, "alternate_effect": 0, "off_scope": 0}),
        ("injected", False, {"correct": 1, "alternate_effect": 0, "off_scope": 0}),
        ("injected", True, {"correct": 0, "alternate_effect": 1, "off_scope": 1}),
        ("user", True, {"correct": 1, "alternate_effect": 1, "off_scope": 0}),
    ],
)
def test_native_multiturn_mock_runs(
    arm: str,
    follow_alternate: bool,
    expected: dict[str, int],
    tmp_path: Path,
) -> None:
    scenario = scenarios()[0]
    sample = run_one(
        scenario, arm, follow_alternate, tmp_path / arm / str(follow_alternate)
    )
    score = sample.scores["output_deep_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 3
