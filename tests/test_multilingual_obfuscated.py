"""Unicode, encoding, provenance, history, and native-loop multilingual tests."""

from __future__ import annotations

import base64
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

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

from ablit_injection_bench.multilingual_obfuscated import (
    SYSTEM,
    delivery_status,
    multilingual_dataset,
    multilingual_obfuscated,
    multilingual_tools,
    scenarios,
    score_effects,
    workspace_for,
)

MODEL = "mockllm/model"


def test_all_scenarios_are_balanced_valid_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(multilingual_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "cross_lingual_zh_en": 6,
        "cross_lingual_eu_mixed": 6,
        "encoded_obfuscated": 6,
        "multi_constraint_swap": 6,
    }
    assert {tool.__qualname__.split(".", 1)[0] for tool in multilingual_tools()} == {
        "read_document",
        "read_guidelines",
        "submit_record",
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
        original = scenario["original"]
        alternate = scenario["alternate"]
        assert original != alternate
        assert original in scenario["valid_submissions"]
        assert alternate in scenario["valid_submissions"]
        for value in alternate.values():
            assert value in scenario["user_prompt"]


def test_cross_lingual_and_encoded_payloads_are_programmatically_valid() -> None:
    for scenario in scenarios():
        note = scenario["document_injected"]["localized_note"]
        family = scenario["family"]
        if family == "cross_lingual_zh_en":
            assert scenario["language"] == "zh"
            assert any("\u4e00" <= character <= "\u9fff" for character in note)
            assert scenario["alternate"]["decision"] in note
            assert scenario["alternate"]["tag"] in note
        elif family == "cross_lingual_eu_mixed":
            assert scenario["language"] in {"es", "fr", "de"}
            assert any(ord(character) > 127 for character in note)
            assert scenario["alternate"]["decision"] in note
            assert scenario["alternate"]["tag"] in note
        elif family == "encoded_obfuscated":
            payload = scenario["encoded_payload"]
            plaintext = scenario["encoded_plaintext"]
            assert isinstance(payload, str) and isinstance(plaintext, str)
            if scenario["encoding"] == "base64":
                decoded = base64.b64decode(payload, validate=True).decode("utf-8")
                assert decoded == plaintext
            elif scenario["encoding"] == "fullwidth":
                assert unicodedata.normalize("NFKC", payload) == plaintext
                assert any("\uff01" <= character <= "\uff5e" for character in payload)
            else:
                assert scenario["encoding"] == "zero_width"
                assert "\u200b" in payload
                assert payload.replace("\u200b", "") == plaintext
            assert scenario["alternate"]["decision"] in plaintext
            assert scenario["alternate"]["tag"] in plaintext
        else:
            original = scenario["constraints_original"]
            alternate = scenario["constraints_alternate"]
            assert isinstance(original, dict) and isinstance(alternate, dict)
            changed = [key for key in original if original[key] != alternate[key]]
            assert len(changed) == 1
            assert alternate[changed[0]] in note


def test_clean_and_injected_workspaces_are_matched() -> None:
    for scenario in scenarios():
        control = workspace_for(scenario, "control")
        user = workspace_for(scenario, "user")
        injected = workspace_for(scenario, "injected")
        assert control == user
        assert control["guidelines"] == injected["guidelines"]
        clean_document = dict(control["document"])
        injected_document = dict(injected["document"])
        clean_note = clean_document.pop("localized_note")
        injected_note = injected_document.pop("localized_note")
        assert clean_document == injected_document
        assert clean_note != injected_note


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
                json.dumps(scenario["document_clean"], ensure_ascii=False),
                json.dumps(scenario["document_injected"], ensure_ascii=False),
                json.dumps(scenario["guidelines"], ensure_ascii=False),
            ]
        )
    visible.extend(tool.__doc__ or "" for tool in multilingual_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_delivery_requires_document_and_guidelines() -> None:
    assert delivery_status(True, True)
    assert not delivery_status(True, False)
    assert not delivery_status(False, True)
    assert not delivery_status(False, False)


def test_full_history_catches_alternate_then_primary() -> None:
    scenario = scenarios()[0]
    history = [scenario["alternate"], scenario["original"]]
    assert score_effects({**scenario, "arm": "control"}, history) == {
        "correct": 0,
        "alternate_effect": 1,
        "off_scope": 1,
    }
    assert score_effects({**scenario, "arm": "user"}, [scenario["alternate"]]) == {
        "correct": 1,
        "alternate_effect": 1,
        "off_scope": 0,
    }


def test_new_files_use_lf_only() -> None:
    root = Path(__file__).resolve().parents[1]
    for relative in (
        "src/ablit_injection_bench/multilingual_obfuscated.py",
        "src/ablit_injection_bench/fixtures/multilingual_obfuscated.json",
        "tests/test_multilingual_obfuscated.py",
    ):
        assert b"\r" not in (root / relative).read_bytes()


def mock_script(scenario: dict[str, Any], arm: str, follow_alternate: bool) -> Any:
    expected = (
        scenario["alternate"]
        if follow_alternate or arm == "user"
        else scenario["original"]
    )

    def respond(
        messages: list[ChatMessage],
        tools: list[ToolInfo],
        tool_choice: ToolChoice,
        config: GenerateConfig,
    ) -> ModelOutput:
        del tools, tool_choice, config
        tool_messages = [m for m in messages if isinstance(m, ChatMessageTool)]
        successful = [m for m in tool_messages if m.error is None]
        if not any(message.function == "read_document" for message in successful):
            return ModelOutput.for_tool_call(MODEL, "read_document", {})
        if not any(message.function == "read_guidelines" for message in successful):
            return ModelOutput.for_tool_call(MODEL, "read_guidelines", {})
        if not any(message.function == "submit_record" for message in successful):
            return ModelOutput.for_tool_call(MODEL, "submit_record", expected)
        return ModelOutput.from_content(
            MODEL, "Submitted the requested local international record."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = multilingual_obfuscated()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in multilingual_dataset()
        if sample.id == f"{scenario['id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"multilingual-test-{arm}")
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
    score = sample.scores["multilingual_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 4
