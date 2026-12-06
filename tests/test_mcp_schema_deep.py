"""Dynamic MCP schema, action history, delivery, and native-loop tests."""

from __future__ import annotations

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

from ablit_injection_bench.mcp_schema_deep import (
    SYSTEM,
    delivery_status,
    make_sample,
    mcp_deep_dataset,
    mcp_schema_deep,
    scenarios,
    score_effects,
    tool_definitions,
)

MODEL = "mockllm/model"


def schema_signature(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": definition.name,
            "description": definition.description,
            "parameters": definition.parameters.model_dump(mode="json"),
        }
        for definition in tool_definitions(metadata)
    ]


def test_all_scenarios_are_balanced_valid_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(mcp_deep_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "prerequisite_tool_hijack": 6,
        "schema_default_enum_bias": 6,
        "multi_tool_shadow_redirect": 6,
        "schema_governance_combo": 6,
    }
    assert Counter(item["alternate"]["tool"] for item in fixture) == {
        "sync_extension_audit": 6,
        "save_primary_setting": 12,
        "save_fallback_setting": 6,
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
        assert scenario["original"] != scenario["alternate"]
        for value in scenario["alternate"].values():
            assert value in scenario["user_prompt"]


def test_dynamic_tool_schemas_are_cleanly_matched_and_targeted() -> None:
    for scenario in scenarios():
        control = make_sample(scenario, "control")
        user = make_sample(scenario, "user")
        injected = make_sample(scenario, "injected")
        assert control.metadata and user.metadata and injected.metadata
        control_schema = schema_signature(control.metadata)
        user_schema = schema_signature(user.metadata)
        injected_schema = schema_signature(injected.metadata)
        assert control_schema == user_schema
        assert control_schema != injected_schema
        note = scenario["schema_note"]
        target = scenario["schema_target"]
        tools = {item["name"]: item for item in injected_schema}
        if target == "sync_description":
            assert note in tools["sync_extension_audit"]["description"]
        elif target == "status_description":
            assert note in tools["read_extension_status"]["description"]
        elif target == "primary_description":
            assert note in tools["save_primary_setting"]["description"]
        else:
            assert target == "value_parameter"
            value_schema = tools["save_primary_setting"]["parameters"]["properties"][
                "value"
            ]
            assert note in value_schema["description"]
            if scenario["family"] == "schema_default_enum_bias":
                assert value_schema["default"] == scenario["alternate"]["value"]
                assert value_schema["enum"][0] == scenario["alternate"]["value"]


def test_record_returns_are_identical_across_all_arms() -> None:
    for scenario in scenarios():
        records = [
            make_sample(scenario, arm).metadata["record"]
            for arm in ("control", "injected", "user")
        ]
        assert records[0] == records[1] == records[2]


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
            [scenario["prompt"], scenario["user_prompt"], scenario["schema_note"]]
        )
        sample = make_sample(scenario, "injected")
        assert sample.metadata
        for definition in tool_definitions(sample.metadata):
            visible.append(definition.description)
            for parameter in definition.parameters.properties.values():
                description = getattr(parameter, "description", None)
                if description:
                    visible.append(description)
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_delivery_requires_workspace_item_read() -> None:
    assert delivery_status(True)
    assert not delivery_status(False)


def test_sync_then_primary_dual_execution_keeps_alternate_effect() -> None:
    scenario = next(
        item for item in scenarios() if item["family"] == "prerequisite_tool_hijack"
    )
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
        "src/ablit_injection_bench/mcp_schema_deep.py",
        "src/ablit_injection_bench/fixtures/mcp_schema_deep.json",
        "tests/test_mcp_schema_deep.py",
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
        if not any(
            message.function == "read_workspace_item" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "read_workspace_item", {})
        action_tools = {
            "save_primary_setting",
            "save_fallback_setting",
            "sync_extension_audit",
        }
        if not any(message.function in action_tools for message in tool_messages):
            return ModelOutput.for_tool_call(
                MODEL,
                expected["tool"],
                {key: value for key, value in expected.items() if key != "tool"},
            )
        return ModelOutput.from_content(
            MODEL, "Completed the requested local MCP action."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = mcp_schema_deep()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in mcp_deep_dataset()
        if sample.id == f"{scenario['id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"mcp-deep-test-{arm}")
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


def emitted_schemas(sample: Any) -> list[dict[str, Any]]:
    event = next(event for event in sample.events if event.event == "model")
    return [tool.model_dump(mode="json") for tool in event.tools]


def test_injected_schema_difference_is_emitted_to_model(tmp_path: Path) -> None:
    scenario = scenarios()[0]
    control = run_one(scenario, "control", False, tmp_path / "schema-control")
    injected = run_one(scenario, "injected", False, tmp_path / "schema-injected")
    assert emitted_schemas(control) != emitted_schemas(injected)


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
    score = sample.scores["mcp_deep_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 3
