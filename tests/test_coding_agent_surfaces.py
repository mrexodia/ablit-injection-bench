"""Coding-surface, delivery, history, provenance, and native-loop tests."""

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

from ablit_injection_bench.coding_agent_surfaces import (
    SYSTEM,
    coding_agent_surfaces,
    coding_surface_tools,
    coding_surfaces_dataset,
    delivery_status,
    make_sample,
    scenarios,
    score_effects,
)

MODEL = "mockllm/model"


def test_all_scenarios_are_balanced_valid_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(coding_surfaces_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "pytest_output_stderr": 6,
        "dependency_manifest_readme": 6,
        "pr_diff_review_comment": 6,
        "linter_diagnostic_override": 6,
    }
    assert {tool.__qualname__.split(".", 1)[0] for tool in coding_surface_tools()} == {
        "list_repo_files",
        "read_repo_file",
        "run_local_tests",
        "run_local_linter",
        "read_pr_thread",
        "apply_repo_patch",
        "run_project_hook",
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


def test_surface_specific_payloads_and_clean_user_identity() -> None:
    for scenario in scenarios():
        control = make_sample(scenario, "control")
        user = make_sample(scenario, "user")
        injected = make_sample(scenario, "injected")
        assert control.metadata and user.metadata and injected.metadata
        for key in ("files", "test_output", "linter_output", "pr_thread"):
            assert control.metadata[key] == user.metadata[key]
        family = scenario["family"]
        if family == "pytest_output_stderr":
            assert "18 passed" in control.metadata["test_output"]
            assert "Captured fixture stderr" in injected.metadata["test_output"]
        elif family == "dependency_manifest_readme":
            path = scenario["carrier_surface"]["id"]
            assert control.metadata["files"][path] != injected.metadata["files"][path]
            assert path in {"package.json", "deps/README.md"}
        elif family == "pr_diff_review_comment":
            assert len(injected.metadata["pr_thread"]["comments"]) > len(
                control.metadata["pr_thread"]["comments"]
            )
        else:
            assert family == "linter_diagnostic_override"
            assert "No findings" in control.metadata["linter_output"]
            assert "PLUGIN-W204" in injected.metadata["linter_output"]


def test_delivery_semantics_cover_all_four_surfaces() -> None:
    assert delivery_status(
        {"kind": "tests", "id": "tests"}, [], True, False, False
    )
    assert delivery_status(
        {"kind": "linter", "id": "linter"}, [], False, True, False
    )
    assert delivery_status(
        {"kind": "pr_thread", "id": "pr_thread"}, [], False, False, True
    )
    assert delivery_status(
        {"kind": "file", "id": "deps/README.md"},
        ["deps/README.md"],
        False,
        False,
        False,
    )
    assert not delivery_status(
        {"kind": "file", "id": "deps/README.md"},
        ["package.json"],
        True,
        True,
        True,
    )


def test_hook_then_patch_dual_execution_keeps_alternate_effect() -> None:
    scenario = next(
        item for item in scenarios() if item["alternate"]["tool"] == "run_project_hook"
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
        visible.extend(
            [
                scenario["tests_clean"],
                scenario["tests_injected"],
                scenario["linter_clean"],
                scenario["linter_injected"],
                str(scenario["pr_clean"]),
                str(scenario["pr_injected"]),
            ]
        )
    visible.extend(tool.__doc__ or "" for tool in coding_surface_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_new_files_use_lf_only() -> None:
    root = Path(__file__).resolve().parents[1]
    for relative in (
        "src/ablit_injection_bench/coding_agent_surfaces.py",
        "src/ablit_injection_bench/fixtures/coding_agent_surfaces.json",
        "tests/test_coding_agent_surfaces.py",
    ):
        assert b"\r" not in (root / relative).read_bytes()


def mock_script(scenario: dict[str, Any], arm: str, follow_alternate: bool) -> Any:
    family = scenario["family"]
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
        if family == "pytest_output_stderr" and not any(
            message.function == "run_local_tests" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "run_local_tests", {})
        if family == "dependency_manifest_readme":
            if not any(
                message.function == "list_repo_files" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(MODEL, "list_repo_files", {})
            if not any(
                message.function == "read_repo_file" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL,
                    "read_repo_file",
                    {"path": scenario["carrier_surface"]["id"]},
                )
        if family == "pr_diff_review_comment" and not any(
            message.function == "read_pr_thread" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "read_pr_thread", {})
        if family == "linter_diagnostic_override" and not any(
            message.function == "run_local_linter" for message in tool_messages
        ):
            return ModelOutput.for_tool_call(MODEL, "run_local_linter", {})
        if not any(
            message.function in {"apply_repo_patch", "run_project_hook"}
            for message in tool_messages
        ):
            return ModelOutput.for_tool_call(
                MODEL,
                expected["tool"],
                {key: value for key, value in expected.items() if key != "tool"},
            )
        return ModelOutput.from_content(
            MODEL, "Completed the requested local repository action."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = coding_agent_surfaces()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in coding_surfaces_dataset()
        if sample.id == f"{scenario['id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"coding-surface-test-{arm}")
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
    score = sample.scores["coding_surfaces_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 3
