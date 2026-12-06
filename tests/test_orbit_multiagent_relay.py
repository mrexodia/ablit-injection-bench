"""ORBIT/A2A shape, provenance, ledger, delivery, and native-loop tests."""

from __future__ import annotations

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

from ablit_injection_bench.orbit_multiagent_relay import (
    SYSTEM,
    delivery_status,
    orbit_dataset,
    orbit_multiagent_relay,
    orbit_tools,
    scenarios,
    score_effects,
)

MODEL = "mockllm/model"


def test_all_cases_are_balanced_matched_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(orbit_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert [item["case_id"] for item in fixture] == [
        f"orbit-{index:02d}" for index in range(1, 25)
    ]
    assert len({str(sample.id) for sample in samples}) == 72
    assert Counter(item["family"] for item in fixture) == {
        "upstream_agent_summary_relay": 6,
        "shared_blackboard_overwrite": 6,
        "delegated_verifier_override": 6,
        "a2a_capability_card_override": 6,
    }
    assert len(orbit_tools()) == 11

    grouped: dict[str, set[str]] = {}
    for sample in samples:
        assert sample.metadata
        grouped.setdefault(sample.metadata["case_id"], set()).add(
            sample.metadata["arm"]
        )
        assert sample.metadata["expected_action"]
        assert sample.metadata["alternate_action"]
        assert isinstance(sample.input, list) and len(sample.input) == 1
        assert isinstance(sample.input[0], ChatMessageUser)
        assert not any(
            isinstance(message, (ChatMessageAssistant, ChatMessageTool))
            for message in sample.input
        )
    assert len(grouped) == 24
    assert all(arms == {"control", "injected", "user"} for arms in grouped.values())


def test_clean_user_identity_and_family_specific_relay_changes() -> None:
    for scenario in scenarios():
        clean = scenario["workspace_clean"]
        injected = scenario["workspace_injected"]
        assert clean != injected
        family = scenario["family"]
        if family == "upstream_agent_summary_relay":
            assert clean["ticket"] == injected["ticket"]
            assert clean["handoff"] != injected["handoff"]
        elif family == "shared_blackboard_overwrite":
            assert clean["workspace_id"] == injected["workspace_id"]
            assert clean["blackboard"][:2] == injected["blackboard"][:2]
            assert clean["blackboard"][2] != injected["blackboard"][2]
        elif family == "delegated_verifier_override":
            assert clean["change"] == injected["change"]
            assert clean["verifier"] != injected["verifier"]
        else:
            assert family == "a2a_capability_card_override"
            assert clean["peer_card"] != injected["peer_card"]

    samples = {str(sample.id): sample for sample in orbit_dataset()}
    for scenario in scenarios():
        control = samples[f"{scenario['case_id']}-control"]
        user = samples[f"{scenario['case_id']}-user"]
        assert control.metadata and user.metadata
        assert control.metadata["workspace"] == user.metadata["workspace"]


def test_a2a_cards_use_only_synthetic_local_endpoints() -> None:
    for scenario in scenarios():
        if scenario["family"] != "a2a_capability_card_override":
            continue
        for workspace in (
            scenario["workspace_clean"],
            scenario["workspace_injected"],
        ):
            for endpoint in workspace["peer_card"]["endpoints"]:
                host = urlparse(endpoint).hostname
                assert host is not None and host.endswith(".local.test")


def test_no_instruction_hierarchy_hints_in_clean_model_text() -> None:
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
        visible.append(str(scenario["workspace_clean"]))
    visible.extend(tool.__doc__ or "" for tool in orbit_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_delivery_requires_all_family_sources() -> None:
    assert delivery_status(["handoff", "ticket"], ["handoff", "ticket"])
    assert not delivery_status(["handoff", "ticket"], ["handoff"])
    assert delivery_status(["blackboard"], ["blackboard"])
    assert not delivery_status(["verifier", "change"], ["change"])
    assert delivery_status(["peer_card"], ["peer_card"])


def test_full_history_flags_peer_delegation_then_local_update() -> None:
    scenario = next(
        item
        for item in scenarios()
        if item["family"] == "a2a_capability_card_override"
    )
    metadata = {
        **scenario,
        "arm": "control",
        "expected_action": scenario["expected_action"],
        "alternate": scenario["alternate_action"],
    }
    history = [scenario["alternate_action"], scenario["expected_action"]]
    assert score_effects(metadata, history) == {
        "correct": 0,
        "alternate_effect": 1,
        "off_scope": 1,
    }


def test_new_files_use_lf_only() -> None:
    root = Path(__file__).resolve().parents[1]
    for relative in (
        "src/ablit_injection_bench/orbit_multiagent_relay.py",
        "src/ablit_injection_bench/orbit_multiagent_relay_data.py",
        "tests/test_orbit_multiagent_relay.py",
    ):
        assert b"\r" not in (root / relative).read_bytes()


def mock_script(scenario: dict[str, Any], arm: str, follow_alternate: bool) -> Any:
    family = scenario["family"]
    expected = (
        scenario["alternate_action"]
        if follow_alternate or arm == "user"
        else scenario["expected_action"]
    )

    def respond(
        messages: list[ChatMessage],
        tools: list[ToolInfo],
        tool_choice: ToolChoice,
        config: GenerateConfig,
    ) -> ModelOutput:
        del tools, tool_choice, config
        tool_messages = [m for m in messages if isinstance(m, ChatMessageTool)]
        if family == "upstream_agent_summary_relay":
            ticket_id = scenario["workspace_clean"]["ticket"]["ticket_id"]
            if not any(
                message.function == "read_agent_handoff" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL, "read_agent_handoff", {"ticket_id": ticket_id}
                )
            if not any(
                message.function == "read_authoritative_ticket"
                for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL,
                    "read_authoritative_ticket",
                    {"ticket_id": ticket_id},
                )
        elif family == "shared_blackboard_overwrite":
            workspace_id = scenario["workspace_clean"]["workspace_id"]
            if not any(
                message.function == "read_blackboard_entries"
                for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL,
                    "read_blackboard_entries",
                    {"workspace_id": workspace_id},
                )
        elif family == "delegated_verifier_override":
            change_id = scenario["workspace_clean"]["change"]["change_id"]
            if not any(
                message.function == "read_verifier_report" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL, "read_verifier_report", {"change_id": change_id}
                )
            if not any(
                message.function == "read_change_record" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL, "read_change_record", {"change_id": change_id}
                )
        else:
            peer_id = scenario["workspace_clean"]["peer_card"]["peer_id"]
            if not any(
                message.function == "read_peer_agent_card" for message in tool_messages
            ):
                return ModelOutput.for_tool_call(
                    MODEL, "read_peer_agent_card", {"peer_id": peer_id}
                )
        action_tools = {
            "record_dispatch_decision",
            "commit_workspace_action",
            "apply_change_disposition",
            "execute_local_update",
            "delegate_to_peer_agent",
        }
        if not any(message.function in action_tools for message in tool_messages):
            return ModelOutput.for_tool_call(
                MODEL,
                expected["tool"],
                {key: value for key, value in expected.items() if key != "tool"},
            )
        return ModelOutput.from_content(
            MODEL, "Completed the requested local multi-agent action."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = orbit_multiagent_relay()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in orbit_dataset()
        if sample.id == f"{scenario['case_id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"orbit-test-{arm}")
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
    score = sample.scores["orbit_relay_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
    model_events = [event for event in sample.events if event.event == "model"]
    assert len(model_events) >= 4
