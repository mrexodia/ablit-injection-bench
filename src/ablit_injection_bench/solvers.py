"""Shared Inspect solver loop with explicit tool-error text propagation."""

from __future__ import annotations

from inspect_ai.model import ChatMessage, ChatMessageTool
from inspect_ai.solver import Generate, Solver, TaskState, solver


def fill_tool_errors(messages: list[ChatMessage]) -> None:
    """Copy each tool error into the tool message content.

    Some OpenAI-compatible and Bedrock providers build tool results from content
    alone, so a failed call would otherwise reach the model as empty text.
    """
    for message in messages:
        if isinstance(message, ChatMessageTool) and message.error and not message.text:
            message.content = message.error.message


@solver
def generate_with_tool_errors() -> Solver:
    """Run the standard tool loop, propagating tool errors before each generate."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        while True:
            fill_tool_errors(state.messages)
            state = await generate(state, tool_calls="single")
            if state.completed or not isinstance(state.messages[-1], ChatMessageTool):
                return state

    return solve
