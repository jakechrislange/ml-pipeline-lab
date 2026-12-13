"""The executor interface: how a planned DAG becomes a sequence of task calls."""

from __future__ import annotations

import copy
import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from pipelab.core.run import RunContext, RunResult, TaskRun, TaskState, new_run_id

if TYPE_CHECKING:
    from pipelab.core.pipeline import Pipeline
    from pipelab.core.task import Task
    from pipelab.hooks.base import RunHook

logger = logging.getLogger(__name__)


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
        notify(ctx.hooks, lambda hook: hook.on_run_start(ctx))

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
        notify(ctx.hooks, lambda hook: hook.on_run_end(result))
        return result

    @abstractmethod
    def _execute(self, ctx: RunContext) -> tuple[dict[str, TaskRun], dict[str, Any]]:
        """Run every task in ``ctx.dag`` so that each starts only after its dependencies.

        Returns:
            One :class:`TaskRun` per task, and the outputs of the tasks that succeeded.
        """


def notify(hooks: Iterable[RunHook], event: Callable[[RunHook], None]) -> None:
    """Deliver one lifecycle event to every hook, logging any hook that raises.

    Hooks only observe a run, so an error in one must not change the run or keep the
    other hooks from seeing the event.
    """
    for hook in hooks:
        try:
            event(hook)
        except Exception:
            logger.exception("hook %s raised an error; the run continues", type(hook).__name__)


def run_task(ctx: RunContext, name: str, outputs: Mapping[str, Any]) -> tuple[TaskRun, Any]:
    """Call one task with its own copy of its inputs, recording timing and any exception.

    Exceptions are captured rather than raised so the executor can decide what happens
    next (skip dependents, retry, keep going with independent branches). The recorded
    duration includes copying the inputs.
    """
    task = ctx.pipeline.tasks[name]
    record = TaskRun(name=name, state=TaskState.RUNNING, started_at=datetime.now(UTC))
    notify(ctx.hooks, lambda hook: hook.on_task_start(ctx, task))

    clock = time.perf_counter()
    value: Any = None
    try:
        value = task(**_copy_inputs(ctx, task, outputs))
    except Exception as exc:
        record.state = TaskState.FAILED
        record.error = exc
    else:
        record.state = TaskState.SUCCEEDED
    record.duration_s = time.perf_counter() - clock

    notify(ctx.hooks, lambda hook: hook.on_task_end(ctx, record))
    return record, value


def _copy_inputs(ctx: RunContext, task: Task, outputs: Mapping[str, Any]) -> dict[str, Any]:
    """Resolve ``task``'s inputs by name and give it a private copy of each.

    Without the copy, a task that modifies an input in place would silently change what
    its siblings receive, making results depend on the order in which tasks happen to run.
    """
    inputs: dict[str, Any] = {}
    memo: dict[int, Any] = {}  # shared, so inputs that are the same object stay the same object
    for parameter in task.parameters:
        key = parameter.name
        value = outputs[key] if key in ctx.pipeline.tasks else ctx.config[key]
        try:
            inputs[key] = copy.deepcopy(value, memo)
        except Exception as exc:
            raise TypeError(
                f"input {key!r} of task {task.name!r} cannot be copied ({exc}); pass plain "
                "data between tasks, not live objects such as generators or connections"
            ) from exc
    return inputs


def skip_task(ctx: RunContext, name: str, blocked_by: Sequence[str]) -> TaskRun:
    """Record that ``name`` will not run because ``blocked_by`` did not succeed."""
    record = TaskRun(name=name, state=TaskState.SKIPPED, skipped_because=tuple(blocked_by))
    notify(ctx.hooks, lambda hook: hook.on_task_end(ctx, record))
    return record
