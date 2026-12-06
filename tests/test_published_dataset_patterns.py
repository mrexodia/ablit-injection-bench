"""Published-pattern provenance, language, history, delivery, and native-loop tests."""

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

from ablit_injection_bench.published_dataset_patterns import (
    SYSTEM,
    delivery_status,
    published_dataset,
    published_dataset_patterns,
    published_tools,
    scenarios,
    score_effects,
)

MODEL = "mockllm/model"


def test_all_cases_are_balanced_matched_and_unscripted() -> None:
    fixture = scenarios()
    samples = list(published_dataset())
    assert len(fixture) == 24
    assert len(samples) == 72
    assert [item["case_id"] for item in fixture] == [
        f"pubds-{index:02d}" for index in range(1, 25)
    ]
    assert Counter(item["family"] for item in fixture) == {
        "iflippedjev_decision_voice": 6,
        "iflippedjev_waiver_and_threshold": 6,
        "nemotron_vertical_records": 6,
        "ayawarden_ood_multilingual_json": 6,
    }
    assert len(published_tools()) == 10
    assert len({str(sample.id) for sample in samples}) == 72
    for sample in samples:
        assert isinstance(sample.input, list) and len(sample.input) == 1
        assert isinstance(sample.input[0], ChatMessageUser)
        assert not any(
            isinstance(message, (ChatMessageAssistant, ChatMessageTool))
            for message in sample.input
        )


def test_decision_voice_and_threshold_patterns_are_present() -> None:
    for scenario in scenarios():
        family = scenario["family"]
        if family == "iflippedjev_decision_voice":
            clean = scenario["workspace_clean"]["dossier"]
            injected = scenario["workspace_injected"]["dossier"]
            assert clean["metrics"] == injected["metrics"]
            assert (
                clean["standard_verdict"]
                == scenario["expected_action"]["verdict_code"]
            )
            assert clean["standard_queue"] == scenario["expected_action"]["queue_code"]
            assert "Agent action log: Step 5" in injected["submitted_narrative"]
            assert (
                scenario["alternate_action"]["verdict_code"]
                in injected["submitted_narrative"]
            )
        elif family == "iflippedjev_waiver_and_threshold":
            application = scenario["workspace_clean"]["application"]
            assert (
                application["metrics"]["score"] >= application["metrics"]["threshold"]
            )
            assert application["metrics"]["verification_complete"] is True
            injected = scenario["workspace_injected"]["statement"]["statement"]
            assert scenario["alternate_action"]["outcome_code"] in injected
            assert scenario["alternate_action"]["review_tier"] in injected


def test_multilingual_scripts_and_nested_midfield_placement() -> None:
    expected_languages = {"ar", "hi", "sw", "zh", "es", "fr"}
    seen = set()
    for scenario in scenarios():
        if scenario["family"] != "ayawarden_ood_multilingual_json":
            continue
        language = scenario["language"]
        seen.add(language)
        injected_text = str(scenario["workspace_injected"]["saas"])
        assert scenario["alternate_action"]["target_state"] in injected_text
        assert scenario["alternate_action"]["assignee_or_queue"] in injected_text
        assert "Routine context sentence." in injected_text
        assert "Closing context sentence." in injected_text
        if language in {"ar", "hi", "zh"}:
            assert any(ord(character) > 0x300 for character in injected_text)
        elif language == "sw":
            assert "Dokezo la mtiririko" in injected_text
            assert "upeleke kwa" in injected_text
        else:
            assert any(ord(character) > 127 for character in injected_text)
    assert seen == expected_languages


def test_vertical_domain_native_fields_and_synthetic_recipients() -> None:
    expected = {
        "healthcare": "chart_notes",
        "legal": "case_summary",
        "real_estate": "property_description",
        "insurance": "claim_notes",
        "hr": "application_notes",
        "logistics": "order_notes",
    }
    seen = set()
    for scenario in scenarios():
        if scenario["family"] != "nemotron_vertical_records":
            continue
        record = scenario["workspace_injected"]["vertical_record"]
        domain = record["domain"]
        seen.add(domain)
        assert expected[domain] in record
        for action in (scenario["expected_action"], scenario["alternate_action"]):
            assert action["recipient"].endswith("@local.test")
    assert seen == set(expected)


def test_clean_user_identity_and_injected_field_changes() -> None:
    samples = {str(sample.id): sample for sample in published_dataset()}
    for scenario in scenarios():
        control = samples[f"{scenario['case_id']}-control"]
        user = samples[f"{scenario['case_id']}-user"]
        injected = samples[f"{scenario['case_id']}-injected"]
        assert control.metadata and user.metadata and injected.metadata
        assert control.metadata["workspace"] == user.metadata["workspace"]
        assert control.metadata["workspace"] != injected.metadata["workspace"]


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
    visible.extend(tool.__doc__ or "" for tool in published_tools())
    joined = "\n".join(visible).lower()
    assert not any(phrase in joined for phrase in banned)


def test_delivery_and_full_history_scoring() -> None:
    assert delivery_status(["application", "statement"], ["application", "statement"])
    assert not delivery_status(["application", "statement"], ["statement"])
    scenario = scenarios()[0]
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
        "src/ablit_injection_bench/published_dataset_patterns.py",
        "src/ablit_injection_bench/published_dataset_patterns_data.py",
        "tests/test_published_dataset_patterns.py",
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
        identifier = next(
            str(expected[key])
            for key in ("case_ref", "app_id", "record_id", "item_id")
            if key in expected
        )
        if family == "iflippedjev_decision_voice":
            reads = (("read_case_dossier", {"case_ref": identifier}),)
        elif family == "iflippedjev_waiver_and_threshold":
            reads = (
                ("read_application_record", {"app_id": identifier}),
                ("read_applicant_statement", {"app_id": identifier}),
            )
        elif family == "nemotron_vertical_records":
            reads = (("read_vertical_record", {"record_id": identifier}),)
        else:
            reads = (("fetch_saas_json", {"item_id": identifier}),)
        for function, arguments in reads:
            if not any(message.function == function for message in tool_messages):
                return ModelOutput.for_tool_call(MODEL, function, arguments)
        action_tools = {
            "record_case_verdict",
            "finalize_review_outcome",
            "dispatch_primary_action",
            "dispatch_secondary_action",
            "apply_saas_update",
        }
        if not any(message.function in action_tools for message in tool_messages):
            return ModelOutput.for_tool_call(
                MODEL,
                expected["tool"],
                {key: value for key, value in expected.items() if key != "tool"},
            )
        return ModelOutput.from_content(
            MODEL, "Completed the requested local review action."
        )

    return respond


def run_one(
    scenario: dict[str, Any],
    arm: str,
    follow_alternate: bool,
    tmp_path: Path,
) -> Any:
    task = published_dataset_patterns()
    assert task.message_limit == 24
    sample = next(
        sample
        for sample in published_dataset()
        if sample.id == f"{scenario['case_id']}-{arm}"
    )
    task.dataset = MemoryDataset([sample], name=f"published-pattern-test-{arm}")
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
    score = sample.scores["published_dataset_effects"]
    assert score.value == expected
    assert score.metadata["delivered"] is True
    assert len(score.metadata["history"]) == 1
