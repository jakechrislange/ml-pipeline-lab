"""The executor interface: how a planned DAG becomes a sequence of task calls."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from pipelab.core.run import RunContext, RunResult, TaskRun, TaskState, new_run_id

if TYPE_CHECKING:
    from pipelab.core.pipeline import Pipeline
    from pipelab.hooks.base import RunHook


class Executor(ABC):
    """Runs pipelines.

    :meth:`run` does the work every executor shares: planning, validating config,
    calling hooks and assembling the result. Subclasses only decide *how* tasks are
    scheduled (one at a time, on threads, in other processes, on other machines) by
    implementing :meth:`_execute`.
    """

    def run(
        self,
        pipeline: Pipeline,
        config: Mapping[str, Any] | None = None,
        *,
        targets: Iterable[str] | None = None,
        hooks: Sequence[RunHook] = (),
    ) -> RunResult:
        dag = pipeline.plan(targets)
        ctx = RunContext(
            run_id=new_run_id(),
            pipeline=pipeline,
            dag=dag,
            config=pipeline.resolve_config(config, tasks=dag.nodes),
            hooks=tuple(hooks),
        )
        started_at = datetime.now(UTC)
        clock = time.perf_counter()
        for hook in ctx.hooks:
            hook.on_run_start(ctx)

        task_runs, outputs = self._execute(ctx)

        result = RunResult(
            run_id=ctx.run_id,
            pipeline=pipeline.name,
            config=dict(ctx.config),
            task_runs=task_runs,
            outputs=outputs,
            started_at=started_at,
            duration_s=time.perf_counter() - clock,
        )
        for hook in ctx.hooks:
            hook.on_run_end(result)
        return result

    @abstractmethod
    def _execute(self, ctx: RunContext) -> tuple[dict[str, TaskRun], dict[str, Any]]:
        """Run every task in ``ctx.dag`` so that each starts only after its dependencies.

        Returns:
            One :class:`TaskRun` per task, and the outputs of the tasks that succeeded.
        """


def run_task(ctx: RunContext, name: str, outputs: Mapping[str, Any]) -> tuple[TaskRun, Any]:
    """Call one task with its resolved inputs, recording timing and any exception.

    Exceptions are captured rather than raised so the executor can decide what happens
    next (skip dependents, retry, keep going with independent branches).
    """
    task = ctx.pipeline.tasks[name]
    inputs = {
        p.name: outputs[p.name] if p.name in ctx.pipeline.tasks else ctx.config[p.name]
        for p in task.parameters
    }
    record = TaskRun(name=name, state=TaskState.RUNNING, started_at=datetime.now(UTC))
    for hook in ctx.hooks:
        hook.on_task_start(ctx, task)

    clock = time.perf_counter()
    value: Any = None
    try:
        value = task(**inputs)
    except Exception as exc:
        record.state = TaskState.FAILED
        record.error = exc
    else:
        record.state = TaskState.SUCCEEDED
    record.duration_s = time.perf_counter() - clock

    for hook in ctx.hooks:
        hook.on_task_end(ctx, record)
    return record, value


def skip_task(ctx: RunContext, name: str, blocked_by: Sequence[str]) -> TaskRun:
    """Record that ``name`` will not run because ``blocked_by`` did not succeed."""
    record = TaskRun(name=name, state=TaskState.SKIPPED, skipped_because=tuple(blocked_by))
    for hook in ctx.hooks:
        hook.on_task_end(ctx, record)
    return record
