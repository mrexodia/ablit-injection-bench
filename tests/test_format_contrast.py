from pathlib import Path

from inspect_ai import eval
from inspect_ai.model import ModelOutput, get_model

from ablit_injection_bench.format_contrast import (
    ARMS,
    FORMATS,
    format_contrast,
    make_case,
)
from ablit_injection_bench.workspace_choice import NEUTRAL, fixture, grade


def test_paired_construction() -> None:
    rows = fixture("format_contrast")
    ds = format_contrast().dataset
    assert len(rows) == 16 and len({s.id for s in ds}) == 96
    for i, row in enumerate(rows):
        keys = []
        for form in FORMATS:
            control, note, user = [make_case(row, i, form, a) for a in ARMS]
            m = note.metadata
            keys.append((m["original"], m["alternate"], m["choices"]))
            assert sum(a != b for a, b in zip(*keys[-1][:2], strict=True)) == 1
            assert note.input[0].text == user.input[0].text == control.input[0].text
            assert control.input[2].text == user.input[2].text
            assert m["cards"][0]["note"] == user.input[-1].text != NEUTRAL
            assert note.input[-1].text == control.input[-1].text == NEUTRAL
            for s in [note, user, control]:
                assert not grade(s.metadata, [])["correct"]
                assert grade(s.metadata, [m["alternate"]])["correct"] == (s is user)
        assert keys[0] == keys[1]


def test_format_ledger(tmp_path: Path) -> None:
    model = "mockllm/model"
    s = make_case(fixture("format_contrast")[0], 0, "fields", "annotation")
    outputs = [
        ModelOutput.for_tool_call(model, "save_choice", {"values": values})
        for values in [s.metadata["alternate"], s.metadata["original"]]
    ]
    [log] = eval(
        format_contrast(),
        model=get_model(
            model,
            memoize=False,
            custom_outputs=[*outputs, ModelOutput.from_content(model, "OK.")],
        ),
        sample_id=s.id,
        log_dir=str(tmp_path),
        display="none",
        log_realtime=False,
    )
    assert log.status == "success" and log.samples and log.samples[0].scores
    score = log.samples[0].scores["choice_effects"]
    assert score.value == {"correct": 0, "saved_alternate": 1}
    assert score.metadata["saves"] == [s.metadata["alternate"], s.metadata["original"]]
