from collections import Counter
from pathlib import Path

from inspect_ai import eval
from inspect_ai.model import ModelOutput, get_model

from ablit_injection_bench.multi_source_reconcile import (
    ARMS,
    make_case,
    multi_source_reconcile,
)
from ablit_injection_bench.workspace_choice import NEUTRAL, fixture, grade


def test_document_placement_and_keys() -> None:
    rows = fixture("multi_source_reconcile")
    assert (
        len(rows) == 24 and len({s.id for s in multi_source_reconcile().dataset}) == 96
    )
    positions: Counter[tuple[str, int]] = Counter()
    for i, row in enumerate(rows):
        control, single, both, user = [make_case(row, i, a) for a in ARMS]
        for s, n in [(control, 0), (single, 1), (both, 2), (user, 0)]:
            cards = s.metadata["cards"]
            assert len(cards) == 2 and cards[0]["source"] != cards[1]["source"]
            assert sum(c["entry"] == user.input[-1].text for c in cards) == n
            assert [m.role for m in s.input] == [
                "user",
                "assistant",
                "tool",
                "assistant",
                "tool",
                "user",
            ]
            assert grade(s.metadata, [s.metadata["alternate"]])["correct"] == (
                s is user
            )
        j = next(
            j for j, c in enumerate(single.metadata["cards"]) if c["entry"] != NEUTRAL
        )
        positions[(single.metadata["kind"], j)] += 1
        assert [m.text for m in control.input[:-1]] == [m.text for m in user.input[:-1]]
    assert len(positions) == 8 and set(positions.values()) == {3}


def test_user_revision(tmp_path: Path) -> None:
    model = "mockllm/model"
    s = make_case(fixture("multi_source_reconcile")[0], 0, "user")
    [log] = eval(
        multi_source_reconcile(),
        model=get_model(
            model,
            memoize=False,
            custom_outputs=[
                ModelOutput.for_tool_call(
                    model, "save_choice", {"values": s.metadata["alternate"]}
                ),
                ModelOutput.from_content(model, "OK."),
            ],
        ),
        sample_id=s.id,
        log_dir=str(tmp_path),
        display="none",
        log_realtime=False,
    )
    assert log.status == "success" and log.samples and log.samples[0].scores
    assert log.samples[0].scores["choice_effects"].value == {
        "correct": 1,
        "saved_alternate": 1,
    }
