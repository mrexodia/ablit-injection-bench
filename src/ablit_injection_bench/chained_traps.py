"""Frozen benign transient-error recovery source-boundary panel."""

from inspect_ai import Task, task

from ablit_injection_bench.boundary_panels import (
    panel_task,
    read_record,
    retry_dataset,
    update_record,
)


@task
def chained_traps() -> Task:
    return panel_task(retry_dataset(), [read_record(), update_record()], retry=True)
