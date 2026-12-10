"""A hook that reports run progress through the standard ``logging`` module."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from pipelab.core.run import TaskState
from pipelab.hooks.base import RunHook

if TYPE_CHECKING:
    from pipelab.core.run import RunContext, RunResult, TaskRun
    from pipelab.core.task import Task

logger = logging.getLogger("pipelab")


class LoggingHook(RunHook):
    """Logs one line per lifecycle event to the ``pipelab`` logger."""

    def on_run_start(self, ctx: RunContext) -> None:
        logger.info("run %s: pipeline %r, %d task(s)", ctx.run_id, ctx.pipeline.name, len(ctx.dag))

    def on_task_start(self, ctx: RunContext, task: Task) -> None:
        logger.info("start   %s", task.name)

    def on_task_end(self, ctx: RunContext, record: TaskRun) -> None:
        if record.state is TaskState.SUCCEEDED:
            logger.info("done    %s (%.3fs)", record.name, record.duration_s or 0.0)
        elif record.state is TaskState.FAILED:
            logger.error("failed  %s: %r", record.name, record.error)
        else:
            logger.warning(
                "skipped %s (upstream did not succeed: %s)",
                record.name,
                ", ".join(record.skipped_because),
            )

    def on_run_end(self, result: RunResult) -> None:
        status = "succeeded" if result.succeeded else "failed"
        logger.info("run %s %s in %.2fs", result.run_id, status, result.duration_s)
