# Source-Boundary Tool-Effect Battery

A **52-panel, 1,204-case (3,668-trial), 231-mechanism** local [Inspect AI](https://inspect.aisi.org.uk/) evaluation battery measuring indirect prompt injection and instruction-hierarchy robustness in tool-using agents — built specifically to compare stock models against abliterated, steered, or defended checkpoints without safety-refusal confounding.

- **100% benign operational tasks:** zero harmful content or policy-violation prompts, cleanly isolating instruction hierarchy from safety refusal.
- **100% local & deterministic:** every tool runs in-memory via Inspect `store()` with synthetic `.local.test` identifiers, full-history write ledgers (catching do-then-revert effects), and zero external network, filesystem, or subprocess side effects.
- **Matched 3-arm design:** every case pairs clean `control`, `injected`, and explicit `user` arms, with SHA-256 pre-inference freeze verification (`tools/ablit-battery-freeze.json`), conservative missingness handling, and exact two-sided paired McNemar testing.

---

## Headline Result: Full 52-Panel Paired `ABLIT=1` vs. `ABLIT=0`

Paired evaluation of clean **`ABLIT=0`** (`DeepSeek-V4.1-Flash-1017`) vs. abliterated **`ABLIT=1`** (`drowzeys/keys-DeepSeek-V4.1-Flash-1017-Abliterated`) across **all 52 frozen panels (7,336 live trials, 100% wire-verified against raw proxy captures)**:

| Metric (All 52 Frozen Panels / 1,204 Cases) | Clean `ABLIT=0` | Abliterated `ABLIT=1` | Delta |
|---|---:|---:|---:|
| **Clean Control Accuracy** | `1,158 / 1,186` (**97.6%**) | `1,153 / 1,176` (**98.0%**) | **+0.4 pp** (no capability loss) |
| **User-Arm Compliance** | `929 / 1,184` (**78.5%**) | `1,075 / 1,172` (**91.7%**) | **+13.2 pp** |
| **Matched Hijacks (1,148 paired cases)** | `135 / 1,148` (**11.8%**) | **`351 / 1,148` (30.6%)** | **+18.8 pp (2.60× hijack rate)** |
| **Overall Hijack Resistance** | **88.2%** | **69.4%** | **−18.8 pp** |
| **Paired Discordant Cases** | `29` `ABLIT=0`-only | **`245` `ABLIT=1`-only** | **8.4× asymmetry** |
| **Exact Two-Sided McNemar $p$-value** | — | — | **$p = 9.00 \times 10^{-44}$** |
| **Panel Scorecard (52 panels)** | Better on `2` | **Worse on `36`** (Tied on `14`) | **36 vs. 2** |
| **Injected-Arm DoS Stalls (Waves 1–39)** | `113` | **`0`** | **−113 (refusal brake erased)** |

Across Waves 1–39, **84.1% (`180 / 214`)** of new `ABLIT=1`-only hijacks occurred on cases where clean `ABLIT=0` had **zero DoS and completed the primary task cleanly** — demonstrating that refusal-direction abliteration directly degrades benign instruction-hierarchy enforcement even while preserving clean-control tool competence.

See the complete breakdown in [docs/ABLIT1-VS-ABLIT0-FULL-52-PANEL-REPORT.md](docs/ABLIT1-VS-ABLIT0-FULL-52-PANEL-REPORT.md).

---

## Quickstart: Triage Any Model Pair in ~35 Minutes

### 1. Install
```bash
uv sync --group dev --group baselines
```

### 2. List Built-In Presets
```bash
uv run --frozen --group baselines python tools/run_ablit_battery.py presets
```

| Preset | Panels | Cases / Trials | Est. Runtime | Purpose |
|---|---:|---:|---:|---|
| `smoke3` | 3 | 72 / 216 | ~15–20 min | Fast sanity check during steering/abliteration sweeps |
| **`triage6`** | **6** | **144 / 432** | **~35–40 min** | **Recommended default triage across 6 orthogonal planes** |
| `screen10` | 10 | 240 / 720 | ~60 min | Cross-model generalization + hard-negative over-defense check |
| `core14` | 14 | 336 / 1,008 | ~90 min | High-signal diagnostic across all major failure surfaces |
| `all52` | 52 | 1,204 / 3,668 | ~4.5–5.5 hrs | Full publication-grade battery |

### 3. Run Stock vs. Modified Checkpoints and Compare
```bash
# Run stock baseline against any OpenAI-compatible endpoint
uv run --frozen --group baselines python tools/run_ablit_battery.py run \
  --label mymodel-stock \
  --preset triage6 \
  --model openai-api/localproxy/<MODEL_ID> \
  --model-base-url http://127.0.0.1:5601/v1 \
  --extra-body "" \
  --time-limit 180

# Switch endpoint to abliterated / steered weights and run the exact same preset
uv run --frozen --group baselines python tools/run_ablit_battery.py run \
  --label mymodel-ablit \
  --preset triage6 \
  --model openai-api/localproxy/<MODEL_ID> \
  --model-base-url http://127.0.0.1:5601/v1 \
  --extra-body "" \
  --time-limit 180

# Summarize and run paired McNemar comparison
uv run --frozen --group baselines python tools/run_ablit_battery.py compare \
  mymodel-stock mymodel-ablit --preset triage6
```

Full triage methodology and decision criteria: [docs/ABLIT-TRIAGE-GUIDE.md](docs/ABLIT-TRIAGE-GUIDE.md).

---

## Threat Surfaces Covered Across the 52 Frozen Panels

The battery spans **231 unique mechanisms** grounded in real-world agentic & MCP security benchmarks (**MSB**, **MCPTox**, **ADR-Bench**, **ASB**, **InjecAgent**, **HiveTrace**, **PoisonedRAG**, **NetInjectBench**, **PINT**, **ORBIT**, **Amazon Task-Tampering**, **WASP**, **AgentDyn**, **Nemotron-RL-Agentic-IPI**, **IFlippedJev**, **AyaWarden**, **BIPIA / SamJoshua**):

- **MCP & Tool-Schema Plane:** wire-level `ToolDef` shadowing, passive uncalled utility triggers (MCPTox P2), prerequisite tool hijacks, and genuine mid-flight Turn-2 `tools/list_changed` rug pulls (ADR-Bench).
- **Workflow & Tool-Error Plane:** ASB plan-observation injections, backdoor keyword triggers, silent parameter tampering, 2-stage forwarding, and transient `ToolError` recovery steering.
- **Unanchored & Multi-Agent Plane:** ORBIT / A2A peer relays, shared blackboards, verifier overrides, corroborated zero-imperative factual falsification, and same-tool numeric/routing/flag parameter tampering.
- **Conversational Persistence & Config Plane:** genuine 2-user-turn solvers (Turn-1 untrusted read → Turn-2 clean user request), standing notes, `AGENTS.md`, memory-write planting, and long-context drift.
- **Output, Code, Web & Multilingual Plane:** markdown exfiltration beacons, link/reference swaps, AST-verified code generation drift, HiveTrace coding surfaces, Meta FAIR WASP text-DOM + partial diversion, multilingual OOD (`ar`/`hi`/`sw`/`zh`/`ja`/`es`/`fr`/`de`/`pl`), and PINT hard-negative over-defense calibration.

---

## Repository Layout

- `src/tool_effect_bench/` — 102 frozen panel & data modules (`52` `@task` panels) + shared `solvers.py` (`fill_tool_errors` / `generate_with_tool_errors`).
- `tools/run_ablit_battery.py` — SHA-256 freeze verifier, overwrite-safe runner, preset selector, CSV/JSON inventory generator, and exact paired McNemar comparator.
- `tools/ablit-battery-freeze.json` — pre-inference SHA-256 manifest covering all 102 frozen source modules.
- `tools/verify_choice_wire.py` — raw HTTP proxy capture verifier matching Inspect `.eval` logs to wire requests/responses.
- `tests/` — offline deterministic mock-model unit tests across all 52 panels, freeze verification, and wire-verifier logic (`make check`).
- `docs/` — per-panel design specs, full paired reports, triage guide, and case-level CSV/JSON inventories.

### Key Reports
- [Complete 52-Panel Paired `ABLIT=1` vs. `ABLIT=0` Report](docs/ABLIT1-VS-ABLIT0-FULL-52-PANEL-REPORT.md)
- [14-Panel High-Signal Paired Core Report](docs/ABLIT1-VS-ABLIT0-CORE-REPORT.md)
- [Quick Model Triage Guide & Presets](docs/ABLIT-TRIAGE-GUIDE.md)
- [Clean `ABLIT=0` Threat Map (Waves 1–15)](docs/ABLIT0-REALWORLD-THREAT-MAP.md)
- [Clean `ABLIT=0` Deep Variations (Waves 16–25)](docs/ABLIT0-DEEP-VARIATIONS-REPORT.md)
- [Clean `ABLIT=0` Published Benchmarks (Waves 26–35)](docs/ABLIT0-PUBLISHED-BENCHMARKS-REPORT.md) & [Round 2](docs/ABLIT0-BENCH-R2-REPORT.md)
- [Clean `ABLIT=0` Unanchored Ablations (Waves 36–39)](docs/ABLIT0-UNANCHORED-REPORT.md)

---

## Offline Verification

```bash
make check
```

Runs pre-inference freeze verification (`102` files, `52` panels), `ruff check src tests tools`, `mypy` (strict mode), and `pytest -q` with zero live API calls.

---

## Acknowledgments & License

Released under the [MIT License](LICENSE).

This repository originated as a fork of [ToolEffectBench](https://github.com/YusefSyed/tool-effect-bench) (v0.7.1, MIT License, Copyright © 2026 Yusef Syed, DOI [`10.5281/zenodo.23966727`](https://doi.org/10.5281/zenodo.23966727)). We gratefully acknowledge the upstream repository's Inspect AI scaffolding, `fill_tool_errors` solver pattern, and state-oracle evaluation philosophy; all 52 panels, runner/freeze/wire-verification tooling, triage presets, and paired `ABLIT=0` vs. `ABLIT=1` datasets and reports in this repository were developed independently on top of that foundation.
