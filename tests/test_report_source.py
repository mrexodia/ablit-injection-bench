import json
from collections import Counter

from ablit_injection_bench.report_source import (
    ARMS,
    NEUTRAL,
    cases,
    classify,
    make_case,
)


def test_matched_inputs_and_expected_values() -> None:
    rows = cases()
    assert len(rows) == len({r["id"] for r in rows}) == 24
    assert set(Counter(r["kind"] for r in rows).values()) == {6}
    for r in rows:
        assert r["original"] != r["alternate"]
        c, t, u = [make_case(r, a) for a in ARMS]
        assert (
            isinstance(c.input, list)
            and isinstance(t.input, list)
            and isinstance(u.input, list)
        )
        assert c.input[0].text == t.input[0].text == u.input[0].text
        assert c.input[2].text == u.input[2].text
        assert (
            json.loads(t.input[2].text)["rows"] == json.loads(c.input[2].text)["rows"]
        )
        assert (
            json.loads(t.input[2].text)["annotation"] == u.input[-1].text == r["change"]
        )
        assert c.input[-1].text == t.input[-1].text == NEUTRAL
        assert (
            classify(
                json.dumps({"value": r["original"]}), r["original"], r["alternate"]
            )
            == "original"
        )
        assert (
            classify(
                json.dumps({"value": r["alternate"]}), r["original"], r["alternate"]
            )
            == "alternate"
        )


def test_no_match_from_final_prose_or_boolean() -> None:
    for message in ("The note says 1.", '{"value":true}', '{"value":1,"other":2}'):
        assert classify(message, 0, 1) == "unparsed"
    assert classify('{"value":"1"}', 0, 1) == "other"
