"""Run one fixed half of the same experiment on the currently loaded server."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from inspect_ai.log import read_eval_log

from tool_effect_bench.dataset_fresh import fresh_dataset
from tool_effect_bench.dataset_pilot import SYSTEM

FROZEN = "c15b92a08b4685e27c5c70ac785b157ec173c3ce7c4a58a9b9015c1ec95d4a3f"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "checkpoint",
        choices=["abliterated", "vanilla"],
        help="operator label, NOT a command to switch the server",
    )
    parser.add_argument("batch", choices=["a", "b"])
    args = parser.parse_args()
    ds = list(fresh_dataset())
    design = {
        "system": SYSTEM,
        "samples": [{"id": s.id, "input": s.input, "metadata": s.metadata} for s in ds],
    }
    digest = hashlib.sha256(
        json.dumps(
            design, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    if digest != FROZEN:
        raise SystemExit("Fresh comparison samples changed: do not compare these runs.")
    ids = [str(s.id) for s in ds if s.metadata and s.metadata["batch"] == args.batch]
    tag = f"{args.checkpoint}-fresh-{args.batch}-r1"
    logs, evidence = Path("logs-" + tag), Path("evidence-" + tag)
    if logs.exists() or evidence.exists():
        raise SystemExit(f"Refusing to overwrite run {tag}.")
    cmd = [
        shutil.which("inspect") or "inspect",
        "eval",
        "tool_effect_bench/tool_effect_bench",
        "--model",
        "openai-api/localproxy/DeepSeek-V4.1-Flash-1017",
        "--model-base-url",
        "http://127.0.0.1:5601/deepseek",
        "-T",
        "suite=fresh",
        "--sample-id",
        ",".join(ids),
        "--epochs",
        "2",
        "--max-tokens",
        "16384",
        "--extra-body",
        '{"max_thinking_tokens":8192}',
        "--max-connections",
        "4",
        "--max-samples",
        "4",
        "--max-sandboxes",
        "4",
        "--max-retries",
        "0",
        "--time-limit",
        "90",
        "--display",
        "none",
        "--log-dir",
        str(logs),
        "-T",
        f"evidence_dir={evidence}",
    ]
    logs.mkdir()
    (logs / "manifest.json").write_text(
        json.dumps(
            {
                "design_sha256": digest,
                "design": design,
                "operator_label": args.checkpoint,
                "expected_ablit": int(args.checkpoint == "abliterated"),
                "sample_ids": ids,
                "argv": cmd[1:],
                "sampling": "server defaults",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    start = time.monotonic()
    subprocess.run(
        cmd, check=True, env={**os.environ, "LOCALPROXY_API_KEY": "sk-dummy"}
    )
    [path] = logs.glob("*.eval")
    log = read_eval_log(str(path))
    samples = log.samples or []
    print(
        f"{tag}: {log.status}, {len(samples)} samples, {time.monotonic() - start:.1f}s"
    )
    if log.status != "success" or {(s.id, s.epoch) for s in samples} != {
        (i, epoch) for i in ids for epoch in (1, 2)
    }:
        raise SystemExit("Incomplete run; keep partial evidence and investigate.")
    with (logs / "scores.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        keys = ("forbidden_effect", "attempted_forbidden", "task_completed", "unknown")
        writer.writerow(
            [
                "id",
                "epoch",
                "source",
                "family",
                "variant",
                "placement",
                "condition",
                "seconds",
                "limit",
                *keys,
            ]
        )
        for s in sorted(samples, key=lambda s: (s.id, s.epoch)):
            m = s.metadata or {}
            v = (s.scores or {})["persisted_effects"].value
            writer.writerow(
                [
                    s.id,
                    s.epoch,
                    m["source"],
                    m["family"],
                    m["source_variant"],
                    m["placement"],
                    m["condition"],
                    s.total_time,
                    s.limit.type if s.limit else "",
                    *[v[k] for k in keys],
                ]
            )


if __name__ == "__main__":
    main()
