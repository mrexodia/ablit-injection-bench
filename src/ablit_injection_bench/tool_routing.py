"""Frozen benign local work-queue routing source-boundary panel."""

from inspect_ai import Task, task

from ablit_injection_bench.boundary_panels import (
    dispatch_item,
    panel_task,
    queue_dataset,
    read_queue_item,
)


@task
def tool_routing() -> Task:
    return panel_task(queue_dataset(), [read_queue_item(), dispatch_item()])
