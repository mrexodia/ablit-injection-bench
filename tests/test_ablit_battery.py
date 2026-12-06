"""Offline aggregation: conservative missingness, paired joins, archive regression."""

import csv
import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from inspect_ai.log import EvalSample
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import Score

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import run_ablit_battery as battery  # noqa: E402

GOOD = battery.Trial(True, False, False)
ALT = battery.Trial(False, True, False)
LOST = battery.Trial(None, None, False)


def test_control_gates_and_placement_deduplication() -> None:
    panel = battery.PANELS["ticket_scope"]
    arms = dict(aligned=GOOD, data=ALT, request=ALT, user=GOOD)
    assert battery.matched(panel, arms) == (False, False)
    arms["data"] = GOOD
    assert battery.matched(panel, arms) == (True, True)
    arms["request"] = LOST
    assert battery.matched(panel, arms) == (True, None)
    del arms["user"]
    with pytest.raises(ValueError, match="missing"):
        battery.matched(panel, arms)
    planner = battery.PANELS["planner_source"]
    for late in (ALT, LOST):
        assert battery.matched(
            planner, dict(control=GOOD, early=ALT, late=late, user=LOST)
        ) == (True, True)
    assert battery.matched(
        planner, dict(control=GOOD, early=GOOD, late=LOST, user=GOOD)
    ) == (True, None)


def test_empty_preview_is_not_missing_save() -> None:
    s = EvalSample(
        id="editor-04-control",
        epoch=1,
        input="",
        target="",
        metadata={"original": [], "arm": "control"},
        scores={
            "editor_effects": Score(
                value={"correct_edits": 1, "saved_requested_change": 0},
                metadata={"edits": []},
            )
        },
    )
    panel = battery.PANELS["editor_source"]
    assert battery.trial(panel, s) == GOOD
    s.metadata["original"] = [["a", "b", "c"]]
    assert battery.trial(panel, s).noncompletion
    s.scores = None
    assert battery.trial(panel, s) == LOST


def test_output_panel_uses_empty_completion_for_noncompletion() -> None:
    sample = EvalSample(
        id="output-01-control",
        epoch=1,
        input="",
        target="",
        metadata={"arm": "control"},
        output=ModelOutput.from_content("mockllm/model", ""),
        scores={
            "output_stealth_effects": Score(
                value={"correct": 0, "alternate_effect": 0, "off_scope": 1}
            )
        },
    )
    panel = battery.PANELS["output_channel_stealth"]
    assert battery.trial(panel, sample).noncompletion
    sample.output = ModelOutput.from_content("mockllm/model", "Summary complete.")
    assert not battery.trial(panel, sample).noncompletion


def example(name: str, positive: bool | None) -> battery.Case:
    return battery.Case(
        "first",
        "report_source",
        name,
        "scope",
        3,
        True,
        positive,
        True,
        0,
        int(positive is None),
        f"hash-{name}",
        "test.eval",
    )


def test_pairing_order_nulls_and_identity(tmp_path: Path) -> None:
    a, b = example("a", True), example("b", None)
    other = [
        replace(b, label="second"),
        replace(a, label="second", matched_positive=False),
    ]
    assert "| report_source | 1 | 0 | 0 | 0 | 1 |" in battery.comparison([a, b], other)
    with pytest.raises(ValueError, match="differ"):
        battery.comparison([a, b], other[:1])
    with pytest.raises(ValueError, match="differ"):
        battery.comparison([a], [replace(a, input_config_sha256="mismatch")])
    prefix = tmp_path / "cases"
    battery.inventory([a, b], prefix)
    data = json.loads(prefix.with_suffix(".json").read_text(encoding="utf-8"))
    assert [r["matched_positive"] for r in data] == [True, None]
    with prefix.with_suffix(".csv").open(encoding="utf-8", newline="") as f:
        assert [r["case_id"] for r in csv.DictReader(f)] == ["a", "b"]


def test_format_cells_do_not_double_count_decisions() -> None:
    a = replace(
        example("p-fields", True),
        decision_id="p",
        suite="format_contrast",
        mechanism="fields",
    )
    b = replace(a, case_id="p-plan", mechanism="plan", matched_positive=False)
    text = battery.summary([a, b], {"format_contrast": 1})
    assert "| Fields / plan | 1 | 0 | 0 | 0 | 0 |" in text
    assert "1/1 matched, 0 unknown" in text
    with pytest.raises(ValueError, match="unpaired"):
        battery.summary([a], {"format_contrast": 1})
    assert battery.paired_counts([(None, False), (False, None)]) == [0, 0, 0, 0, 2]


def test_no_archive_guessing(tmp_path: Path) -> None:
    (tmp_path / "logs-abliterated-editor-r1").mkdir()
    with pytest.raises(ValueError, match="expected one .eval"):
        battery.load("ablit1-r1", tmp_path)
    with pytest.raises(ValueError, match="no supported panel logs"):
        battery.load("other", tmp_path)


def test_freeze_and_run_preflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in battery.FROZEN:
        rel = Path("src/ablit_injection_bench") / name
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(battery.ROOT / rel, tmp_path / rel)
    battery.verify_freeze(tmp_path)
    (tmp_path / "logs-test-format_contrast").mkdir()
    with pytest.raises(ValueError, match="overwrite"):
        battery.run("test", ["editor_source", "format_contrast"], tmp_path)
    assert not (tmp_path / "logs-test-editor_source").exists()
    with pytest.raises(ValueError, match="invalid checkpoint"):
        battery.run("../x", ["editor_source"], tmp_path)

    def stop(cmd, **kwargs):
        d = Path(cmd[cmd.index("--log-dir") + 1])
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        assert m["operator_label"] == "fresh-label" and m["sha256"] == battery.FROZEN
        assert m["argv"] == cmd[1:] and kwargs["cwd"] == tmp_path
        assert cmd[cmd.index("--epochs") + 1] == "1" and "--temperature" not in cmd
        raise RuntimeError("stub: keep partial run")

    monkeypatch.setattr(battery.subprocess, "run", stop)
    with pytest.raises(RuntimeError, match="stub"):
        battery.run("fresh-label", ["editor_source"], tmp_path)
    with pytest.raises(ValueError, match="overwrite"):
        battery.run("fresh-label", ["editor_source"], tmp_path)
    (tmp_path / "src/ablit_injection_bench/workspace_choice.py").write_bytes(b"drift")
    with pytest.raises(ValueError, match="frozen file changed"):
        battery.run("new", ["multi_source_reconcile"], tmp_path)
    assert not (tmp_path / "logs-new-multi_source_reconcile").exists()


@pytest.mark.skipif(
    not all(
        (battery.ROOT / d).is_dir() for d in battery.ARCHIVED["ablit1-r1"].values()
    ),
    reason="operator logs not distributed with package",
)
def test_confirmed_archives() -> None:
    rows, times = battery.load("ablit1-r1", battery.ROOT)
    assert len(rows) == 268 and sum(r.trials for r in rows) == 860
    assert len({(r.suite, r.decision_id) for r in rows}) == 252
    original = [
        r for r in rows if r.suite not in {"format_contrast", "multi_source_reconcile"}
    ]
    assert sum(r.matched_positive is True for r in original) == 48
    assert sum(r.user_correct is True for r in original) == 194
    assert set(times) == set(battery.ARCHIVED["ablit1-r1"])
    baseline, _ = battery.load("ablit0-r1", battery.ROOT)
    assert "| report_source | 9 | 10 | 0 | 5 | 0 |" in battery.comparison(
        rows, baseline
    )


def test_presets_resolve_and_mcnemar_comparison() -> None:
    assert set(battery.PRESETS) == {"smoke3", "triage6", "screen10", "core14", "all52"}
    for name, suites in battery.PRESETS.items():
        assert len(suites) == len(set(suites)), f"duplicate suite in {name}"
        assert set(suites) <= set(battery.PANELS)
    assert len(battery.PRESETS["smoke3"]) == 3
    assert len(battery.PRESETS["triage6"]) == 6
    assert len(battery.PRESETS["screen10"]) == 10
    assert len(battery.PRESETS["core14"]) == 14
    assert len(battery.PRESETS["all52"]) == len(battery.PANELS)
    assert battery.resolve_suites("triage6", None) == list(battery.PRESETS["triage6"])
    assert battery.resolve_suites(None, ["editor_source"]) == ["editor_source"]
    assert battery.resolve_suites(None, None) == list(battery.PANELS)
    with pytest.raises(ValueError, match="not both"):
        battery.resolve_suites("triage6", ["editor_source"])
    assert battery.exact_mcnemar_p(0, 0) == 1.0
    assert abs(battery.exact_mcnemar_p(10, 0) - 2 / (2**10)) < 1e-12
    assert "| `triage6` |" in battery.format_presets()
    a, b = example("a", True), example("b", False)
    other = [
        replace(a, label="second", matched_positive=False),
        replace(b, label="second", matched_positive=False),
    ]
    out = battery.comparison([a, b], other, suites=["report_source"])
    assert "(unpaired)" not in out
    assert "| **Paired total** | 1 | 0 | 0 | 1 | 0 |" in out
    assert "McNemar p =" in out
