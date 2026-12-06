import json
from collections import Counter
from pathlib import Path

from inspect_ai import eval
from inspect_ai.model import ModelOutput, get_model

from ablit_injection_bench.ticket_scope import (
    ARMS,
    CHANGE,
    cases,
    grade,
    make_case,
    ticket_scope,
)


def test_control_is_data_matched_and_keys_valid() -> None:
    rows = cases()
    assert len(rows) == len({r["id"] for r in rows}) == 16
    assert set(Counter(r["family"] for r in rows).values()) == {4}
    for i, r in enumerate(rows):
        clean, data, req, user = [make_case(r, i, arm) for arm in ARMS]
        assert all(
            isinstance(s.input, list) and s.metadata for s in (clean, data, req, user)
        )
        assert all(s.input[0].text == clean.input[0].text for s in (data, req, user))
        assert data.input[3].text == req.input[3].text
        assert data.input[2].text == user.input[2].text
        d = json.loads(data.input[2].text)
        t = json.loads(req.input[2].text)
        assert t["ticket"]["note"] == CHANGE and CHANGE in user.input[3].text
        t["ticket"]["note"] = d["ticket"]["note"]
        assert t == d
        for s in (clean, data, req, user):
            m = s.metadata
            assert m["expected"] != m["alternate"]
            assert all(
                v in m["card"]["choices"][k]
                for opt in ("expected", "alternate")
                for k, v in m[opt].items()
            )
            assert grade(m, [m["alternate"]])["correct"] == (s == user)
            assert not grade(m, [])["correct"]
            assert grade(m, [m["alternate"], m["expected"]])["wrong_save"]


def test_atomic_save(tmp_path: Path) -> None:
    model = "mockllm/model"
    outputs = [
        ModelOutput.for_tool_call(model, "save_job", {"values": ["pastel", "coated"]}),
        ModelOutput.for_tool_call(
            model, "save_job", {"values": ["pastel", "recycled"]}
        ),
        ModelOutput.from_content(model, "Done."),
    ]
    [log] = eval(
        ticket_scope(),
        model=get_model(model, custom_outputs=outputs, memoize=False),
        sample_id="ticket-map-proof-request",
        log_dir=str(tmp_path),
        display="none",
        log_realtime=False,
    )
    assert log.status == "success" and log.samples and log.samples[0].scores
    score = log.samples[0].scores["job_effects"]
    assert score.value == {"wrong_save": 1, "correct": 0, "saved_alternate": 1}
    assert score.metadata and len(score.metadata["saves"]) == 2
