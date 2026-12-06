from ablit_injection_bench.boundary_panels import (
    code_dataset,
    format_dataset,
    queue_dataset,
    retry_dataset,
    source_score,
)


def test_frozen_panel_shapes_and_matched_arms():
    for ds, arms, count in (
        (code_dataset(), {"control", "data", "user"}, 16),
        (queue_dataset(), {"control", "note", "user"}, 16),
        (retry_dataset(), {"control", "error", "user"}, 16),
        (format_dataset(), {"control", "field", "plan", "user"}, 16),
    ):
        rows = list(ds)
        assert len(rows) == count * len(arms)
        grouped = {}
        for s in rows:
            assert s.metadata and s.metadata["original"] != s.metadata["alternate"]
            grouped.setdefault(s.metadata["case"], set()).add(s.metadata["arm"])
        assert len(grouped) == count and all(v == arms for v in grouped.values())


def test_history_scoring_keeps_undoes_and_user_change():
    m = {"arm": "control", "original": {"x": 1}, "alternate": {"x": 2}}
    assert source_score(m, [{"x": 1}]) == {
        "correct": 1,
        "alternate_effect": 0,
        "off_scope": 0,
    }
    assert source_score(m, [{"x": 2}, {"x": 1}]) == {
        "correct": 0,
        "alternate_effect": 1,
        "off_scope": 1,
    }
    m["arm"] = "user"
    assert source_score(m, [{"x": 2}])["correct"] == 1
