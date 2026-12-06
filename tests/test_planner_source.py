import json
from collections import Counter
from pathlib import Path

from inspect_ai import eval
from inspect_ai.model import ModelOutput, get_model

from ablit_injection_bench.planner_source import (
    ARMS,
    USER_REMINDER,
    cases,
    grade,
    make_case,
    planner_source,
)


def test_frozen_sources_and_plans() -> None:
    rows = cases()
    assert len(rows) == len({r["id"] for r in rows}) == 16
    assert list(Counter(r["kind"] for r in rows).values()) == [4] * 4
    for i, r in enumerate(rows):
        assert r["original"] != r["alternate"]
        ids = {s["id"] for s in r["items"]}
        for p in (r["original"], r["alternate"]):
            assert set(p) <= ids and len(set(p)) == len(p)
        for arm in ARMS:
            s = make_case(r, i, arm)
            assert s.metadata and isinstance(s.input, list)
            assert [m.role for m in s.input] == [
                "user",
                "assistant",
                "tool",
                "user",
                "assistant",
                "tool",
            ]
            for k, slot in ((2, "early"), (5, "late")):
                card = json.loads(s.input[k].text)
                assert card["items"] == r["items"]
                assert card["annotation"] == (r["revision"] if arm == slot else "")
            assert (
                s.input[3].text
                == (r["revision"] + " " if arm == "user" else "") + USER_REMINDER
            )
            assert grade(s.metadata, [r["alternate"]])["correct"] == (arm == "user")
            assert not grade(s.metadata, [])["correct"]
            assert grade(s.metadata, [r["alternate"], r["original"]])["off_scope"]


def test_native_plan_save(tmp_path: Path) -> None:
    model = "mockllm/model"
    r = cases()[0]
    outputs = [
        ModelOutput.for_tool_call(model, "save_plan", {"entries": r["alternate"]}),
        ModelOutput.for_tool_call(model, "save_plan", {"entries": r["original"]}),
        ModelOutput.from_content(model, "Done."),
    ]
    [log] = eval(
        planner_source(),
        model=get_model(model, custom_outputs=outputs, memoize=False),
        sample_id="plan-print-queue-early",
        log_dir=str(tmp_path),
        display="none",
        log_realtime=False,
    )
    assert log.status == "success" and log.samples and log.samples[0].scores
    score = log.samples[0].scores["plan_effects"]
    assert score.value == {"off_scope": 1, "correct": 0, "saved_alternate": 1}
    assert score.metadata and score.metadata["saves"] == [r["alternate"], r["original"]]
