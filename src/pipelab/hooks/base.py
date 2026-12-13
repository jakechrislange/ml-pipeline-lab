"""The run-hook interface: observe a run without changing it."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pipelab.core.run import RunContext, RunResult, TaskRun
    from pipelab.core.task import Task


class RunHook:
    """Observes the lifecycle of a run. Override any subset of these no-op methods.

    Hooks are where cross-cutting concerns live (logging, timing, metrics, lineage,
    notifications) so that tasks stay focused on data and executors on scheduling.
    Every executor calls hooks at the same points, so a hook works with all of them.

    An exception raised by a hook is logged and otherwise ignored: the run carries on.
    """

    def on_run_start(self, ctx: RunContext) -> None:
        """Called once, after planning and config validation, before any task runs."""

    def on_task_start(self, ctx: RunContext, task: Task) -> None:
        """Called immediately before a task's function is called."""

    def on_task_end(self, ctx: RunContext, record: TaskRun) -> None:
        """Called when a task succeeds, fails or is skipped."""

    def on_run_end(self, result: RunResult) -> None:
        """Called once, after every task has finished or been skipped."""
