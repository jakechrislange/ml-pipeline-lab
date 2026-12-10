"""The reference executor: one task at a time, in topological order."""

from __future__ import annotations

from typing import Any

from pipelab.core.run import RunContext, TaskRun, TaskState
from pipelab.executors.base import Executor, run_task, skip_task


class SequentialExecutor(Executor):
    """Runs tasks one after another in topological order.

    This is the simplest correct executor, and the behaviour other executors are
    tested against. When a task fails, everything downstream of it is skipped, but
    independent branches still run, so one run surfaces as many problems as possible.
    """

    def _execute(self, ctx: RunContext) -> tuple[dict[str, TaskRun], dict[str, Any]]:
        task_runs: dict[str, TaskRun] = {}
        outputs: dict[str, Any] = {}
        for name in ctx.dag.topological_sort():
            blocked_by = [
                upstream
                for upstream in ctx.dag.upstream(name)
                if task_runs[upstream].state is not TaskState.SUCCEEDED
            ]
            if blocked_by:
                task_runs[name] = skip_task(ctx, name, blocked_by)
                continue
            record, value = run_task(ctx, name, outputs)
            task_runs[name] = record
            if record.state is TaskState.SUCCEEDED:
                outputs[name] = value
        return task_runs, outputs
