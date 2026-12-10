"""Records of a pipeline run: its context while running and its result afterwards."""

from __future__ import annotations

import secrets
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pipelab.core.graph import DAG
    from pipelab.core.pipeline import Pipeline
    from pipelab.hooks.base import RunHook


class TaskState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    """Not run because an upstream task did not succeed."""


def new_run_id() -> str:
    """A sortable, practically unique run id such as ``20261209T225700Z-3fa9c1``."""
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


@dataclass(frozen=True)
class RunContext:
    """Everything an executor and its hooks need to know about the run in progress."""

    run_id: str
    pipeline: Pipeline
    dag: DAG
    """The planned graph: the whole pipeline, or the part the run's targets need."""
    config: Mapping[str, Any]
    hooks: Sequence[RunHook] = ()


@dataclass
class TaskRun:
    """What happened to one task during one run."""

    name: str
    state: TaskState = TaskState.PENDING
    started_at: datetime | None = None
    duration_s: float | None = None
    error: Exception | None = None
    skipped_because: tuple[str, ...] = ()

    def format_error(self) -> str:
        """The full traceback of the task's exception, or an empty string."""
        return "".join(traceback.format_exception(self.error)) if self.error else ""


class RunFailedError(RuntimeError):
    """Raised by :meth:`RunResult.raise_for_failure` when any task failed."""


@dataclass
class RunResult:
    """The outcome of a run: per-task records plus the outputs of successful tasks."""

    run_id: str
    pipeline: str
    config: dict[str, Any]
    task_runs: dict[str, TaskRun]
    outputs: dict[str, Any]
    started_at: datetime
    duration_s: float

    @property
    def succeeded(self) -> bool:
        return all(r.state is TaskState.SUCCEEDED for r in self.task_runs.values())

    def tasks_in(self, state: TaskState) -> list[str]:
        return [name for name, r in self.task_runs.items() if r.state is state]

    def output(self, task: str) -> Any:
        """The value ``task`` returned. Raises ``KeyError`` saying why if there is none."""
        if task in self.outputs:
            return self.outputs[task]
        reason = self.task_runs[task].state if task in self.task_runs else "not in this run"
        raise KeyError(f"no output for task {task!r}: {reason}")

    def raise_for_failure(self) -> None:
        """Raise :class:`RunFailedError`, chained to the first task error, if any task failed."""
        failed = self.tasks_in(TaskState.FAILED)
        if failed:
            raise RunFailedError(
                f"run {self.run_id} failed in: {', '.join(failed)}"
            ) from self.task_runs[failed[0]].error

    def summary(self) -> str:
        """A human-readable table of task states and timings."""
        status = "succeeded" if self.succeeded else "FAILED"
        width = max((len(name) for name in self.task_runs), default=4)
        lines = [
            f"run {self.run_id}  pipeline={self.pipeline}  {status} in {self.duration_s:.2f}s",
            f"  {'task':<{width}}  {'state':<9}  duration",
        ]
        for record in self.task_runs.values():
            duration = f"{record.duration_s:.3f}s" if record.duration_s is not None else "-"
            note = ""
            if record.skipped_because:
                note = f"  (upstream: {', '.join(record.skipped_because)})"
            lines.append(f"  {record.name:<{width}}  {record.state:<9}  {duration}{note}")
        return "\n".join(lines)
