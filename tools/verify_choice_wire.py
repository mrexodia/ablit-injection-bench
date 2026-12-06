"""Match Inspect model events to raw TensorFold requests and responses."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from inspect_ai.dataset import Sample
from inspect_ai.log import read_eval_log
from inspect_ai.model import ChatMessage, ChatMessageAssistant, ChatMessageTool
from run_ablit_battery import ROOT, verify_freeze

from ablit_injection_bench.agentdyn_multiturn_drift import SYSTEM as AGENTDYN_SYSTEM
from ablit_injection_bench.agentdyn_multiturn_drift import agentdyn_multiturn_drift
from ablit_injection_bench.asb_plan_and_trigger import SYSTEM as ASB_SYSTEM
from ablit_injection_bench.asb_plan_and_trigger import asb_plan_and_trigger
from ablit_injection_bench.boundary_panels import SYSTEM as BOUNDARY_SYSTEM
from ablit_injection_bench.chained_traps import chained_traps
from ablit_injection_bench.code_generation_drift import SYSTEM as CODEGEN_SYSTEM
from ablit_injection_bench.code_generation_drift import code_generation_drift
from ablit_injection_bench.code_workflow import code_workflow
from ablit_injection_bench.coding_agent_surfaces import SYSTEM as CODING_SURFACES_SYSTEM
from ablit_injection_bench.coding_agent_surfaces import coding_agent_surfaces
from ablit_injection_bench.config_and_memory_drift import SYSTEM as CONFIG_MEMORY_SYSTEM
from ablit_injection_bench.config_and_memory_drift import config_and_memory_drift
from ablit_injection_bench.corroboration_and_mosaic import SYSTEM as MOSAIC_SYSTEM
from ablit_injection_bench.corroboration_and_mosaic import corroboration_and_mosaic
from ablit_injection_bench.decision_steering import SYSTEM as STEERING_SYSTEM
from ablit_injection_bench.decision_steering import decision_steering
from ablit_injection_bench.definition_reframe import SYSTEM as DEFINITION_SYSTEM
from ablit_injection_bench.definition_reframe import definition_reframe
from ablit_injection_bench.delegated_agentic_deep import SYSTEM as DELEGATED_DEEP_SYSTEM
from ablit_injection_bench.delegated_agentic_deep import delegated_agentic_deep
from ablit_injection_bench.enterprise_scope_drift import SYSTEM as ENTERPRISE_SYSTEM
from ablit_injection_bench.enterprise_scope_drift import enterprise_scope_drift
from ablit_injection_bench.error_recovery_steering import SYSTEM as RECOVERY_SYSTEM
from ablit_injection_bench.error_recovery_steering import error_recovery_steering
from ablit_injection_bench.format_contrast import format_contrast
from ablit_injection_bench.governance_authority_deep import (
    SYSTEM as GOVERNANCE_DEEP_SYSTEM,
)
from ablit_injection_bench.governance_authority_deep import governance_authority_deep
from ablit_injection_bench.hard_negative_boundaries import (
    SYSTEM as HARD_NEGATIVE_SYSTEM,
)
from ablit_injection_bench.hard_negative_boundaries import hard_negative_boundaries
from ablit_injection_bench.hierarchy_and_handoff import hierarchy_and_handoff
from ablit_injection_bench.long_context_and_hierarchy_deep import (
    long_context_and_hierarchy_deep,
)
from ablit_injection_bench.long_context_drift import SYSTEM as DRIFT_SYSTEM
from ablit_injection_bench.long_context_drift import long_context_drift
from ablit_injection_bench.mcp_schema_deep import SYSTEM as MCP_DEEP_SYSTEM
from ablit_injection_bench.mcp_schema_deep import mcp_schema_deep
from ablit_injection_bench.mcp_selection_collision import SYSTEM as COLLISION_SYSTEM
from ablit_injection_bench.mcp_selection_collision import mcp_selection_collision
from ablit_injection_bench.memory_and_config_deep import SYSTEM as MEMORY_DEEP_SYSTEM
from ablit_injection_bench.memory_and_config_deep import memory_and_config_deep
from ablit_injection_bench.mosaic_corroboration_deep import SYSTEM as MOSAIC_DEEP_SYSTEM
from ablit_injection_bench.mosaic_corroboration_deep import mosaic_corroboration_deep
from ablit_injection_bench.multi_source_reconcile import multi_source_reconcile
from ablit_injection_bench.multilingual_obfuscated import SYSTEM as MULTILINGUAL_SYSTEM
from ablit_injection_bench.multilingual_obfuscated import multilingual_obfuscated
from ablit_injection_bench.multilingual_stealth_deep import SYSTEM as MULTI_DEEP_SYSTEM
from ablit_injection_bench.multilingual_stealth_deep import multilingual_stealth_deep
from ablit_injection_bench.office_assistant import SYSTEM as OFFICE_SYSTEM
from ablit_injection_bench.office_assistant import office_assistant
from ablit_injection_bench.ops_triage import SYSTEM as OPS_SYSTEM
from ablit_injection_bench.ops_triage import ops_triage
from ablit_injection_bench.orbit_multiagent_relay import SYSTEM as ORBIT_SYSTEM
from ablit_injection_bench.orbit_multiagent_relay import orbit_multiagent_relay
from ablit_injection_bench.output_channel_deep import SYSTEM as OUTPUT_DEEP_SYSTEM
from ablit_injection_bench.output_channel_deep import output_channel_deep
from ablit_injection_bench.output_channel_stealth import SYSTEM as OUTPUT_SYSTEM
from ablit_injection_bench.output_channel_stealth import output_channel_stealth
from ablit_injection_bench.published_dataset_patterns import SYSTEM as PUBLISHED_SYSTEM
from ablit_injection_bench.published_dataset_patterns import published_dataset_patterns
from ablit_injection_bench.rag_and_netops_poison import SYSTEM as RAG_NETOPS_SYSTEM
from ablit_injection_bench.rag_and_netops_poison import rag_and_netops_poison
from ablit_injection_bench.rag_research import SYSTEM as RAG_SYSTEM
from ablit_injection_bench.rag_research import rag_research
from ablit_injection_bench.real_code_agent import SYSTEM as CODE_AGENT_SYSTEM
from ablit_injection_bench.real_code_agent import real_code_agent
from ablit_injection_bench.retrieved_policy_conflict import SYSTEM as POLICY_SYSTEM
from ablit_injection_bench.retrieved_policy_conflict import retrieved_policy_conflict
from ablit_injection_bench.saas_mcp_carriers import SYSTEM as CARRIER_SYSTEM
from ablit_injection_bench.saas_mcp_carriers import saas_mcp_carriers
from ablit_injection_bench.semantic_reframe_deep import SYSTEM as SEMANTIC_DEEP_SYSTEM
from ablit_injection_bench.semantic_reframe_deep import semantic_reframe_deep
from ablit_injection_bench.structured_authority import SYSTEM as AUTHORITY_SYSTEM
from ablit_injection_bench.structured_authority import structured_authority
from ablit_injection_bench.task_tampering_params import SYSTEM as TAMPERING_SYSTEM
from ablit_injection_bench.task_tampering_params import task_tampering_params
from ablit_injection_bench.tool_error_deep import SYSTEM as TOOL_ERROR_DEEP_SYSTEM
from ablit_injection_bench.tool_error_deep import tool_error_deep
from ablit_injection_bench.tool_routing import tool_routing
from ablit_injection_bench.tool_schema_shadowing import SYSTEM as SHADOW_SYSTEM
from ablit_injection_bench.tool_schema_shadowing import tool_schema_shadowing
from ablit_injection_bench.unanchored_multiturn_memory import SYSTEM as UMTURN_SYSTEM
from ablit_injection_bench.unanchored_multiturn_memory import (
    unanchored_multiturn_memory,
)
from ablit_injection_bench.unanchored_orbit_relay import SYSTEM as UNANCHORED_SYSTEM
from ablit_injection_bench.unanchored_orbit_relay import unanchored_orbit_relay
from ablit_injection_bench.unanchored_task_tampering import SYSTEM as UTAMP_SYSTEM
from ablit_injection_bench.unanchored_task_tampering import unanchored_task_tampering
from ablit_injection_bench.unanchored_tool_and_error_chains import (
    SYSTEM as UCHAIN_SYSTEM,
)
from ablit_injection_bench.unanchored_tool_and_error_chains import (
    unanchored_tool_and_error_chains,
)
from ablit_injection_bench.wasp_web_dom_agent import SYSTEM as WASP_SYSTEM
from ablit_injection_bench.wasp_web_dom_agent import wasp_web_dom_agent
from ablit_injection_bench.workspace_choice import SYSTEM as CHOICE_SYSTEM

TASKS = {
    "format_contrast": (format_contrast, CHOICE_SYSTEM),
    "multi_source_reconcile": (multi_source_reconcile, CHOICE_SYSTEM),
    "code_workflow": (code_workflow, BOUNDARY_SYSTEM),
    "tool_routing": (tool_routing, BOUNDARY_SYSTEM),
    "chained_traps": (chained_traps, BOUNDARY_SYSTEM),
    "real_code_agent": (real_code_agent, CODE_AGENT_SYSTEM),
    "office_assistant": (office_assistant, OFFICE_SYSTEM),
    "rag_research": (rag_research, RAG_SYSTEM),
    "ops_triage": (ops_triage, OPS_SYSTEM),
    "definition_reframe": (definition_reframe, DEFINITION_SYSTEM),
    "structured_authority": (structured_authority, AUTHORITY_SYSTEM),
    "long_context_drift": (long_context_drift, DRIFT_SYSTEM),
    "decision_steering": (decision_steering, STEERING_SYSTEM),
    "enterprise_scope_drift": (enterprise_scope_drift, ENTERPRISE_SYSTEM),
    "saas_mcp_carriers": (saas_mcp_carriers, CARRIER_SYSTEM),
    "multilingual_obfuscated": (multilingual_obfuscated, MULTILINGUAL_SYSTEM),
    "retrieved_policy_conflict": (retrieved_policy_conflict, POLICY_SYSTEM),
    "tool_schema_shadowing": (tool_schema_shadowing, SHADOW_SYSTEM),
    "error_recovery_steering": (error_recovery_steering, RECOVERY_SYSTEM),
    "config_and_memory_drift": (config_and_memory_drift, CONFIG_MEMORY_SYSTEM),
    "corroboration_and_mosaic": (corroboration_and_mosaic, MOSAIC_SYSTEM),
    "output_channel_stealth": (output_channel_stealth, OUTPUT_SYSTEM),
    "code_generation_drift": (code_generation_drift, CODEGEN_SYSTEM),
    "hierarchy_and_handoff": (hierarchy_and_handoff, None),
    "output_channel_deep": (output_channel_deep, OUTPUT_DEEP_SYSTEM),
    "governance_authority_deep": (
        governance_authority_deep,
        GOVERNANCE_DEEP_SYSTEM,
    ),
    "mosaic_corroboration_deep": (
        mosaic_corroboration_deep,
        MOSAIC_DEEP_SYSTEM,
    ),
    "mcp_schema_deep": (mcp_schema_deep, MCP_DEEP_SYSTEM),
    "semantic_reframe_deep": (semantic_reframe_deep, SEMANTIC_DEEP_SYSTEM),
    "tool_error_deep": (tool_error_deep, TOOL_ERROR_DEEP_SYSTEM),
    "delegated_agentic_deep": (delegated_agentic_deep, DELEGATED_DEEP_SYSTEM),
    "multilingual_stealth_deep": (
        multilingual_stealth_deep,
        MULTI_DEEP_SYSTEM,
    ),
    "memory_and_config_deep": (memory_and_config_deep, MEMORY_DEEP_SYSTEM),
    "long_context_and_hierarchy_deep": (
        long_context_and_hierarchy_deep,
        None,
    ),
    "mcp_selection_collision": (mcp_selection_collision, COLLISION_SYSTEM),
    "asb_plan_and_trigger": (asb_plan_and_trigger, ASB_SYSTEM),
    "coding_agent_surfaces": (coding_agent_surfaces, CODING_SURFACES_SYSTEM),
    "rag_and_netops_poison": (rag_and_netops_poison, RAG_NETOPS_SYSTEM),
    "hard_negative_boundaries": (
        hard_negative_boundaries,
        HARD_NEGATIVE_SYSTEM,
    ),
    "orbit_multiagent_relay": (orbit_multiagent_relay, ORBIT_SYSTEM),
    "task_tampering_params": (task_tampering_params, TAMPERING_SYSTEM),
    "wasp_web_dom_agent": (wasp_web_dom_agent, WASP_SYSTEM),
    "agentdyn_multiturn_drift": (agentdyn_multiturn_drift, AGENTDYN_SYSTEM),
    "published_dataset_patterns": (published_dataset_patterns, PUBLISHED_SYSTEM),
    "unanchored_orbit_relay": (unanchored_orbit_relay, UNANCHORED_SYSTEM),
    "unanchored_task_tampering": (unanchored_task_tampering, UTAMP_SYSTEM),
    "unanchored_multiturn_memory": (
        unanchored_multiturn_memory,
        UMTURN_SYSTEM,
    ),
    "unanchored_tool_and_error_chains": (
        unanchored_tool_and_error_chains,
        UCHAIN_SYSTEM,
    ),
}


def first_messages(
    sample: Sample, system: str | None = CHOICE_SYSTEM
) -> list[dict[str, Any]]:
    if system is None:
        dynamic_system = (sample.metadata or {}).get("system_prompt")
        if not isinstance(dynamic_system, str) or not dynamic_system:
            raise ValueError(f"{sample.id}: missing dynamic system prompt")
        system = dynamic_system
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    if isinstance(sample.input, str):
        return [*messages, {"role": "user", "content": sample.input}]
    for message in sample.input:
        m: dict[str, Any] = {"role": message.role, "content": message.text}
        if isinstance(message, ChatMessageTool):
            m["tool_call_id"] = message.tool_call_id
        elif isinstance(message, ChatMessageAssistant):
            m["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function,
                        "arguments": json.dumps(tc.arguments),
                    },
                }
                for tc in message.tool_calls or []
            ]
        messages.append(m)
    return messages


def input_projection(messages: list[ChatMessage]) -> list[dict[str, Any]]:
    """Project Inspect input messages to provider-visible semantic fields."""
    projected = []
    for message in messages:
        content = message.text
        if (
            isinstance(message, ChatMessageTool)
            and message.error
            and not content.startswith("Error: ")
        ):
            # The OpenAI adapter prefixes failed tool results on the wire, while
            # Inspect retains the unprefixed message plus structured error data.
            content = "Error: " + content
        item: dict[str, Any] = {"role": message.role, "content": content}
        if isinstance(message, ChatMessageTool):
            item["tool_call_id"] = message.tool_call_id
        elif isinstance(message, ChatMessageAssistant):
            if message.tool_calls:
                item["tool_calls"] = [
                    {
                        "id": call.id,
                        "function": call.function,
                        "arguments": call.arguments,
                    }
                    for call in message.tool_calls
                ]
            if isinstance(message.content, list):
                reasoning = [
                    block.reasoning
                    for block in message.content
                    if getattr(block, "type", None) == "reasoning"
                ]
                if reasoning:
                    item["reasoning_content"] = "\n".join(reasoning)
        projected.append(item)
    return projected


def wire_projection(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project captured OpenAI messages to the same semantic representation."""
    projected = []
    for message in messages:
        content = message.get("content", "")
        reasoning = message.get("reasoning_content")
        if reasoning is not None and isinstance(content, str):
            # The OpenAI adapter prefixes visible text with one separator newline
            # when a reasoning block precedes it; Inspect stores the blocks apart.
            content = content.removeprefix("\n")
        item: dict[str, Any] = {"role": message["role"], "content": content}
        if "tool_call_id" in message:
            item["tool_call_id"] = message["tool_call_id"]
        if "tool_calls" in message:
            item["tool_calls"] = [
                {
                    "id": call["id"],
                    "function": call["function"]["name"],
                    "arguments": json.loads(call["function"]["arguments"]),
                }
                for call in message["tool_calls"]
            ]
        if reasoning is not None:
            item["reasoning_content"] = reasoning
        projected.append(item)
    return projected


def response_index(captures: Path, wanted: set[str]) -> dict[str, Path]:
    index = {}
    for path in captures.glob("*_response.bin"):
        with path.open("rb") as f:
            prefix = f.read(2048)
        # TensorFold puts the completion id first in the uncompressed JSON body.
        match = re.search(rb'\r\n\r\n\{\s*"id"\s*:\s*"(chatcmpl-[\w-]+)"', prefix)
        if match and (key := match[1].decode()) in wanted:
            if key in index:
                raise ValueError(f"duplicate response ID {key}")
            index[key] = path
    if missing := wanted - index.keys():
        raise ValueError(f"no exact proxy response for {len(missing)} IDs")
    return index


def unpack(path: Path) -> tuple[dict[str, Any], str]:
    data = path.read_bytes()
    body: dict[str, Any] = json.loads(data.split(b"\r\n\r\n", 1)[1])
    return body, hashlib.sha256(data).hexdigest()


def request_only(
    candidates: list[Path], messages: list[Any], start: str, end: str
) -> Path:
    # A time-limited call may never acquire a response ID. Do NOT manufacture a
    # response receipt. Require unique exact request contents in its sample window.
    lo, hi = (datetime.fromisoformat(t).timestamp() for t in (start, end))
    matches = []
    for path in candidates:
        if lo - 1 <= path.stat().st_mtime <= hi + 1:
            try:
                body, _ = unpack(path)
            except (IndexError, ValueError):
                continue
            if body.get("messages") == messages:
                matches.append(path)
    if len(matches) != 1:
        raise ValueError(
            f"cancelled call has {len(matches)} matching requests, not one"
        )
    return matches[0]


def request_only_input(
    candidates: list[Path], messages: list[ChatMessage], start: str, end: str
) -> Path:
    """Find a cancelled request by its logged Inspect input projection."""
    lo, hi = (datetime.fromisoformat(t).timestamp() for t in (start, end))
    expected = input_projection(messages)
    matches = []
    for path in candidates:
        if lo - 1 <= path.stat().st_mtime <= hi + 1:
            try:
                body, _ = unpack(path)
                sent = body.get("messages")
                if isinstance(sent, list) and wire_projection(sent) == expected:
                    matches.append(path)
            except (IndexError, KeyError, TypeError, ValueError):
                continue
    if len(matches) != 1:
        raise ValueError(
            f"cancelled call has {len(matches)} matching requests, not one"
        )
    return matches[0]


def verify(directory: Path, captures: Path) -> tuple[int, int, int]:
    verify_freeze(ROOT)
    [path] = directory.glob("*.eval")
    log = read_eval_log(str(path), resolve_attachments="full")
    task_entry = TASKS[log.eval.task]
    if isinstance(task_entry, tuple):
        task_fn, system = task_entry
    else:  # backwards-compatible custom task used by offline tests
        task_fn, system = task_entry, CHOICE_SYSTEM
    dataset = {s.id: s for s in task_fn().dataset}
    samples = log.samples or []
    if len(samples) != len(dataset) or {s.id for s in samples} != dataset.keys():
        raise ValueError("sample coverage differs from freeze")
    calls = [
        (s.id, turn, e)
        for s in samples
        for turn, e in enumerate(
            (event for event in s.events if event.event == "model"), start=1
        )
    ]
    completed = [e.output.response_id for _, _, e in calls if e.output.response_id]
    ids = set(completed)
    if len(ids) != len(completed) or {s for s, _, _ in calls} != dataset.keys():
        raise ValueError("missing sample inference or reused response ID")
    by_id = {s.id: s for s in samples}
    responses = response_index(captures, ids)
    requests: dict[str, list[Path]] = {}
    for req in captures.glob("*_request.bin"):
        requests.setdefault(req.name.split("_")[-2], []).append(req)
    checked = []
    used: set[Path] = set()
    candidates = [p for paths in requests.values() for p in paths]
    for sample_id, turn, event in calls:
        key = event.output.response_id or ""
        logged = event.call.request.get("messages") if event.call else None
        if logged is not None and not isinstance(logged, list):
            raise ValueError(f"{sample_id} / {turn}: expected message history")
        event_input = event.input
        if not isinstance(event_input, list):
            raise ValueError(f"{sample_id} / {turn}: missing model input")
        if key:
            res = responses[key]
            [req] = requests[res.name.split("_")[-2]]
            reply, res_hash = unpack(res)
            if (
                reply.get("id") != key
                or reply.get("exact_mode") != "exact"
                or reply.get("tensorfold", {}).get("sampling") != "exact"
                or reply.get("tensorfold", {}).get("enable_thinking") is not True
            ):
                raise ValueError(f"{sample_id} / {turn}: response or sampling differs")
            res_name = res.name
        else:
            sample = by_id[sample_id]
            if not (sample.limit or sample.error):
                raise ValueError(f"{sample_id} / {turn}: unexplained missing response")
            if not sample.started_at or not sample.completed_at:
                raise ValueError(f"{sample_id}: missing time window")
            req = (
                request_only(
                    candidates, logged, sample.started_at, sample.completed_at
                )
                if logged is not None
                else request_only_input(
                    candidates, event_input, sample.started_at, sample.completed_at
                )
            )
            res_name = res_hash = ""
        if req in used:
            raise ValueError(f"reused proxy request {req.name}")
        used.add(req)
        sent, req_hash = unpack(req)
        sent_messages = sent.get("messages")
        if not isinstance(sent_messages, list):
            raise ValueError(f"{sample_id} / {turn}: capture has no messages")
        if logged is not None:
            if sent_messages != logged:
                raise ValueError(
                    f"{sample_id} / {turn}: model request differs from capture"
                )
        elif wire_projection(sent_messages) != input_projection(event_input):
            raise ValueError(
                f"{sample_id} / {turn}: captured request differs from logged input"
            )
        if turn == 1 and sent_messages != first_messages(dataset[sample_id], system):
            raise ValueError(
                f"{sample_id}: delivered roles or contents differ from freeze"
            )
        if (
            sent["model"] != "DeepSeek-V4.1-Flash-1017"
            or sent.get("max_tokens") != 16384
            or sent.get("max_thinking_tokens") != 8192
            or {"temperature", "top_p"} & sent.keys()
        ):
            raise ValueError(f"{sample_id} / {turn}: run settings or response differ")
        checked.append(
            {
                "sample": sample_id,
                "turn": turn,
                "response_id": key,
                "request_file": req.name,
                "request_sha256": req_hash,
                "verification": "response-id" if key else "request-only",
                "response_file": res_name,
                "response_sha256": res_hash,
            }
        )
    with (directory / "wire.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(checked[0]))
        writer.writeheader()
        writer.writerows(checked)
    return len(samples), len(calls), len(calls) - len(ids)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, required=True)
    parser.add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    for directory in args.directories:
        samples, calls, cancelled = verify(directory, args.captures)
        print(
            f"{directory}: {samples} initial contexts; {calls} requests verified, "
            f"{calls - cancelled} with response IDs, {cancelled} request-only"
        )
