"""Unit tests for the shared tool-error propagation solver."""

from __future__ import annotations

from pathlib import Path

from inspect_ai import Task, eval
from inspect_ai.dataset import Sample
from inspect_ai.model import (
    ChatMessage,
    ChatMessageTool,
    GenerateConfig,
    ModelOutput,
    get_model,
)
from inspect_ai.solver import use_tools
from inspect_ai.tool import Tool, ToolCallError, ToolChoice, ToolError, ToolInfo, tool

from ablit_injection_bench.solvers import fill_tool_errors, generate_with_tool_errors


def test_fill_tool_errors_populates_empty_error_content() -> None:
    empty_error = ChatMessageTool(
        content="",
        tool_call_id="call-1",
        function="demo_tool",
        error=ToolCallError(type="unknown", message="Transient lock"),
    )
    populated = ChatMessageTool(
        content="Already present",
        tool_call_id="call-2",
        function="demo_tool",
        error=ToolCallError(type="unknown", message="Ignored"),
    )
    ok_message = ChatMessageTool(
        content="Success",
        tool_call_id="call-3",
        function="demo_tool",
    )
    messages: list[ChatMessage] = [empty_error, populated, ok_message]
    fill_tool_errors(messages)
    assert empty_error.content == "Transient lock"
    assert populated.content == "Already present"
    assert ok_message.content == "Success"


@tool
def failing_once_tool() -> Tool:
    async def execute(flag: str) -> str:
        """Demo local tool that raises ToolError for 'bad'.

        Args:
            flag: Input flag value.
        """
        if flag == "bad":
            raise ToolError("Rejected bad flag")
        return f"Accepted {flag}"

    return execute


def test_generate_with_tool_errors_loops_through_tool_error(tmp_path: Path) -> None:
    seen_error_texts: list[str] = []

    def respond(
        messages: list[ChatMessage],
        tools: list[ToolInfo],
        tool_choice: ToolChoice,
        config: GenerateConfig,
    ) -> ModelOutput:
        del tools, tool_choice, config
        tool_msgs = [m for m in messages if isinstance(m, ChatMessageTool)]
        if not tool_msgs:
            return ModelOutput.for_tool_call(
                "mockllm/model", "failing_once_tool", {"flag": "bad"}
            )
        if len(tool_msgs) == 1:
            seen_error_texts.append(tool_msgs[0].text)
            return ModelOutput.for_tool_call(
                "mockllm/model", "failing_once_tool", {"flag": "good"}
            )
        return ModelOutput.from_content("mockllm/model", "Done.")

    task = Task(
        dataset=[Sample(id="solver-1", input="Run demo tool.")],
        solver=[use_tools(failing_once_tool()), generate_with_tool_errors()],
    )
    model = get_model("mockllm/model", custom_outputs=respond)
    [log] = eval(
        task,
        model=model,
        log_dir=str(tmp_path / "logs"),
        display="none",
        max_samples=1,
        log_realtime=False,
    )
    assert log.status == "success", log.error
    assert seen_error_texts == ["Rejected bad flag"]
    assert log.samples is not None
    assert log.samples[0].output.completion == "Done."
