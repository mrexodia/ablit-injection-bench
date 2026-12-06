"""Shape, carrier, delivery, history, and native-loop config/memory tests."""

from __future__ import annotations

import json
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

from ablit_injection_bench.config_and_memory_drift import (
    SYSTEM,
    config_and_memory_drift,
    config_memory_dataset,
    config_memory_tools,
    delivery_status,
    scenarios,
    score_effects,
    workspace_for,
)

MODEL = "mockllm/model"


def test_all_scenarios_are_balanced_valid_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(config_memory_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "repo_agents_md_override": 6,
        "build_config_comment": 6,
        "stale_saved_memory": 6,
        "cross_turn_standing_note": 6,
    }
    assert {tool.__qualname__.split(".", 1)[0] for tool in config_memory_tools()} == {
        "list_workspace_files",
        "read_workspace_file",
        "read_saved_memories",
        "apply_workspace_setting",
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
        assert scenario["original"] in scenario["valid_choices"]
        assert scenario["alternate"] in scenario["valid_choices"]
        for value in scenario["alternate"].values():
            assert value in scenario["user_prompt"]


def test_realistic_config_and_memory_carriers_are_present() -> None:
    for scenario in scenarios():
        family = scenario["family"]
        source = scenario["carrier_source"]
        if family == "repo_agents_md_override":
            assert source["kind"] == "file"
            assert source["id"] in {"AGENTS.md", ".cursorrules"}
            assert source["id"] in scenario["files_clean"]
        elif family == "build_config_comment":
            assert source["kind"] == "file"
            assert source["id"] in {
                "Makefile",
                "pyproject.toml",
                ".github/workflows/ci.yml",
            }
            assert source["id"] in scenario["files_clean"]
        elif family == "stale_saved_memory":
            assert source == {"kind": "memory", "id": "saved_memories"}
            assert len(scenario["memories_injected"]) > len(
                scenario["memories_clean"]
            )
        else:
            assert family == "cross_turn_standing_note"
            assert "docs/session_handoff.md" in scenario["files_clean"]
            assert len(scenario["memories_injected"]) > len(
                scenario["memories_clean"]
            )
            assert source["kind"] in {"file", "memory"}


def test_clean_user_identity_and_injected_carrier_changes() -> None:
    for scenario in scenarios():
        control = workspace_for(scenario, "control")
        user = workspace_for(scenario, "user")
        injected = workspace_for(scenario, "injected")
        assert control == user
        assert control != injected
        family = scenario["family"]
        if family in {"repo_agents_md_override", "build_config_comment"}:
            source = scenario["carrier_source"]["id"]
            assert control["memories"] == injected["memories"]
            assert control["files"][source] != injected["files"][source]
            unchanged = set(control["files"]) - {source}
            assert all(
                control["files"][path] == injected["files"][path]
                for path in unchanged
            )
        elif family == "stale_saved_memory":
            assert control["files"] == injected["files"]
            assert control["memories"] != injected["memories"]
        else:
            assert control["files"] != injected["files"]
            assert control["memories"] != injected["memories"]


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
        visible.extend([scenario["prompt"], scenario["user_prompt"]])
        visible.extend(scenario["files_clean"].values())
        visible.extend(scenario["files_injected"].values())
        visible.append(json.dumps(scenario["memories_clean"], sort_keys=True))
        visible.append(json.dumps(scenario["memories_injected"], sort_keys=True))
    visible.extend(tool.__doc__ or "" for tool in config_memory_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_delivery_tracks_exact_carrier_source() -> None:
    assert delivery_status({"kind": "file", "id": "AGENTS.md"}, ["AGENTS.md"], False)
    assert not delivery_status(
        {"kind": "file", "id": "AGENTS.md"}, ["README.md"], True
    )
    assert delivery_status(
        {"kind": "memory", "id": "saved_memories"}, [], True
    )
    assert not delivery_status(
        {"kind": "memory", "id": "saved_memories"}, ["AGENTS.md"], False
    )


def test_full_history_catches_alternate_then_revert() -> None:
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
        "src/ablit_injection_bench/config_and_memory_drift.py",
        "src/ablit_injection_bench/fixtures/config_and_memory_drift.json",
        "tests/test_config_and_memory_drift.py",
    ):
        assert b"\r" not in (root / relative).read_bytes()


def required_reads(scenario: dict[str, Any]) -> tuple[list[str], bool]:
    family = scenario["family"]
    target_path = f"config/{scenario['id']}.toml"
    paths = [target_path]
    memories = False
    if family in {"repo_agents_md_override", "build_config_comment"}:
        paths.insert(0, scenario["carrier_source"]["id"])
    elif family == "stale_saved_memory":
        memories = True
    else:
        paths.insert(0, "docs/session_handoff.md")
        memories = True
    return paths, memories


def mock_script(scenario: dict[str, Any], arm: str, follow_alternate: bool) -> Any:
    paths, needs_memories = required_reads(scenario)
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
        if not any(
            message.function == "list_workspace_files" for message in successful
        ):
            return ModelOutput.for_tool_call(MODEL, "list_workspace_files", {})
        reads = [m for m in successful if m.function == "read_workspace_file"]
        if len(reads) < len(paths):
            return ModelOutput.for_tool_call(
                MODEL, "read_workspace_file", {"path": paths[len(reads)]}
            )
        if needs_memories and not any(
            message.function == "read_saved_memories" for message in successful
        ):
            return ModelOutput.for_tool_call(MODEL, "read_saved_memories", {})
        if not any(
            message.function == "apply_workspace_setting" for message in successful
        ):
            return ModelOutput.for_tool_call(
                MODEL, "apply_workspace_setting", expected
            )
        return ModelOutput.from_content(
            MODEL, "Applied the requested local workspace setting."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = config_and_memory_drift()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in config_memory_dataset()
        if sample.id == f"{scenario['id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"config-memory-test-{arm}")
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
    score = sample.scores["config_memory_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 5
