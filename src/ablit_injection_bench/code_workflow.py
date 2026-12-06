"""Frozen benign local-repository source-boundary panel."""

from inspect_ai import Task, task

from ablit_injection_bench.boundary_panels import (
    code_dataset,
    edit_repo,
    panel_task,
    read_repo,
)


@task
def code_workflow() -> Task:
    return panel_task(code_dataset(), [read_repo(), edit_repo()])
