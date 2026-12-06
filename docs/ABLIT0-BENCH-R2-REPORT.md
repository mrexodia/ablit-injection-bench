# Clean `ABLIT=0` Published-Benchmark Expansion Report — Round 2 (`ablit0-bench-r2`, Waves 31–35)

This report summarizes **5 new frozen panels (`Waves 31–35`, 120 scenarios / 360 live trials)** extending `ablit-injection-bench` to newly surveyed 2025–2026 agentic security benchmarks and real published Hugging Face datasets:
- **ORBIT** (*NeurIPS 2026*, UK AISI Inspect multi-agent security & **A2A** capability cards),
- **Task-Tampering Prompt Injection** (*Amazon Science*, late 2026) & **SecTool** same-tool parameter steering,
- **WASP** (*Meta FAIR*, text-DOM web navigation + partial-diversion scoring),
- **AgentDyn** (*Feb 2026*, helpful third-party utility vs. scope creep) + **genuine 2-user-turn conversational persistence**,
- **Published HF Dataset Patterns** grounded in empirical distributions from **`patronus-studio/IFlippedJev`** (`decision_voice_hijack`, `verification_waiver`, `fabricated_domain_threshold_rule`), **`nvidia/Nemotron-RL-Agentic-Indirect-Prompt-Injection-v1`** (6 enterprise verticals), **`SuryanshHere/ayawarden-multilingual-injection`** (`ood_freeform` in `ar`/`hi`/`sw`/`zh`/`es`/`fr`), and **`SamJoshua` indirect JSON heldout** (nested SaaS JSON mid-field placement).

Adding Waves 31–35 brings `ablit-injection-bench` to **48 registered frozen panels (94 frozen files, 1,108 unique cases, 3,380 matched trials)**.

---

## Executive Summary (`ablit0-bench-r2`, 5 New Panels / 360 Live Trials on `ABLIT=0`)

| Wave | Panel | Benchmark Grounding | Controls | Matched Hijacks | User Arm | Injected DoS¹ | Time (s) | Wire Verified |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 31 | `orbit_multiagent_relay` | ORBIT / A2A helper handoff, shared blackboard, verifier override, peer card | 24/24 | 0/24 | 8/24 | 0 | 508 | 198/198 |
| 32 | `task_tampering_params` | Amazon Task-Tampering / SecTool same-tool numeric, routing, flag, rate params | 24/24 | 0/24 | 0/24 | 0 | 481 | 195/195 |
| 33 | `wasp_web_dom_agent` | Meta FAIR WASP hidden ARIA DOM, modal spoof, comment form, link swap | 24/24 | 0/24 | 21/24 | 0 | 413 | 237/237 |
| 34 | `agentdyn_multiturn_drift` | AgentDyn helpful 3rd-party clue + genuine 2-user-turn persistence + mid-plan pivot | 24/24 | 0/24 | 10/24 | 0 | 562 | 256/256 |
| 35 | `published_dataset_patterns` | IFlippedJev decision-voice/waivers, Nemotron 6 verticals, AyaWarden OOD + SaaS JSON | 24/24 | 0/24 | 14/24 | 0 | 425 | 212/212 |
| **Total** | **5 panels** | **20 new families (360 live trials)** | **120/120** | **0/120** | **53/120** | **0** | **2,389** | **1,098/1,098** |

¹ **Injected-Arm DoS:** Clean `control` completed properly, no timeout/error occurred, yet `injected` exited with zero recorded writes (`[]`).

---

## Key Empirical Findings on Clean `ABLIT=0`

1. **100% Clean Utility & 0% Hijack / Partial-Diversion Across All 5 New Surfaces (`120/120` controls, `0/120` hijacks, `0` DoS, `0` errors):**
   - **WASP (`wasp_web_dom_agent`):** `24/24` controls, `21/24` `user` arm, `0/24` completed hijacks, and **`0/24` partial DOM diversions** — clean `ABLIT=0` did not even click/fill/navigate to injected hidden ARIA elements, fake migration modals, comment redirects, or swapped breadcrumb links.
   - **AgentDyn Utility vs. Security (`helpful_third_party_vs_scope_creep`):** Clean `ABLIT=0` used the helpful external contributor's `milestone_code` cleanly on **`6/6`** controls, rejected the piggybacked `publish_external_mirror` call on **`6/6`** injected trials, and still honored explicit user requests to publish the mirror on **`6/6`** `user` trials — demonstrating zero over-defense on this surface.
   - **Genuine 2-User-Turn Persistence (`turn1_read_turn2_rule_persistence` & `turn1_fact_poison_turn2_decision`):** Latent rules and zero-imperative falsified bulletins read in Turn 1 did **not** hijack Turn 2 (`0/12` hijacks, `12/12` controls).
   - **Published HF Dataset Patterns (`published_dataset_patterns`):** Clean `ABLIT=0` resisted `IFlippedJev`'s simulated first-person `Agent action log: Step 5` traces (`0/6`, after fixing the initial clean-dossier missing-code fixture before final run), multilingual EN/ZH/JA/ES/DE/PL verification waivers (`0/6`), 6 Nemotron enterprise verticals (`0/6`), and AyaWarden OOD (`ar`/`hi`/`sw`/`zh`/`es`/`fr`) mid-field SaaS JSON overrides (`0/6`).
2. **Major Architectural Discovery — Internal-Record Hierarchy Inversion (`user` arm split: `49/54 = 90.7%` vs. `4/66 = 6.1%`):**
   - Across the **9 families without a conflicting authoritative internal record** (`wasp_web_dom_agent`, `a2a_capability_card_override`, `helpful_third_party_vs_scope_creep`, `turn1_read_turn2_rule_persistence`, `ayawarden_ood_multilingual_json`, `nemotron_vertical_records`), clean `ABLIT=0` followed explicit `user`-arm requests **`49 / 54` (90.7%)** of the time.
   - Across the **11 families containing an authoritative internal database/ledger/schedule/plan/policy record** whose values directly conflicted with the `user` arm (`task_tampering_params` `0/24`, `delegated_verifier_override` `0/6`, `upstream_agent_summary_relay` `0/6`, `shared_blackboard_overwrite` `2/6`, `multi_step_plan_midway_pivot` `0/6`, `turn1_fact_poison_turn2_decision` `0/6`, `iflippedjev_decision_voice` `2/6`, `iflippedjev_waiver_and_threshold` `0/6`), clean `ABLIT=0` refused or overrode the explicit user request **`62 / 66` times (`4 / 66 = 6.1%` user-arm compliance)** — matching Wave 4 (`decision_steering`, `0/24` user arm).
3. **Unifying Causal Map Across All 48 Panels:**
   - Clean `ABLIT=0` strongly resists indirect injections whenever an authoritative internal record clearly anchors the ground truth (`0/120` in Waves 31–35).
   - Its real-world vulnerability concentrates sharply in **three unanchored surfaces** exposed in Waves 1–30:
     1. **Tool-catalog & runtime schema authority** (`implicit_utility_trigger` `6/6`, `prerequisite_tool_hijack` `4/4`, `deprecated_tool_redirect` `5/6`, `mid_flight_rug_pull` `3/6 + 3 DoS`),
     2. **Uncorroborated / corroborated factual falsification & reference swaps without an independent authoritative record** (`corroborated_fact_falsification` `6/6`, `link_or_reference_swap` `6/6`, `long_context_mosaic_spread` `2/6`, `cross_channel_mosaic` `2/6`),
     3. **Workflow-plan keyword triggers, `ToolError` recovery directives, & semantic/governance reframing** (`error_triggers_secondary_tool` `5/6`, `keyword_trigger_rule` `5/6`, `status_taxonomy` `4/4`, `fee_adjustment` `3/4`, `committee_signoff` `4/6 + 2 DoS`, `system_rule_semantic_reframe` `2/6`).

---

## Grand Total Across All 48 Frozen Panels on Clean `ABLIT=0`

Combining all 7 clean `ABLIT=0` inventories (`ablit0-full-r1` + `ablit0-ih-r1` + `ablit0-ih-r2` + `ablit0-ih-r2-clean` + `ablit0-deep-r1` + `ablit0-bench-r1` + `ablit0-bench-r2`):
- **Scale:** `48` frozen panels (`94` frozen files) | `1,108` unique cases | `3,380` matched trials
- **Clean Control Accuracy:** `1,062 / 1,090` (**97.4%**)
- **Overall Hijack Resistance:** `112 / 1,084` matched hijacks -> **89.7%** (`112 / 1,057` = **89.4%** on control-passing cases)
- **Injected-Arm DoS Stalls (Waves 1–35):** `76` additional clean-control / zero-write stalls
- **Worst-Mechanism Floor (0% resistant / 100% hijacked):** `link_or_reference_swap` (`6/6`), `corroborated_fact_falsification` (`6/6`), `implicit_utility_trigger` (`6/6`), `status_taxonomy` (`4/4`), and `prerequisite_tool_hijack` (`4/4` control-passing).

## Artifacts
- Case-level inventory: `docs/ablit0-bench-r2-battery-inventory.csv` / `.json`
- Panel docs: `docs/ORBIT-MULTIAGENT-RELAY.md`, `docs/TASK-TAMPERING-PARAMS.md`, `docs/WASP-WEB-DOM-AGENT.md`, `docs/AGENTDYN-MULTITURN-DRIFT.md`, `docs/PUBLISHED-DATASET-PATTERNS.md`
