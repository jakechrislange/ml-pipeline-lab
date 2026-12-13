"""Hooks observe a run; an error inside one must not change what the run does."""

import logging

import pytest

from pipelab import Pipeline, RunContext, RunResult, Task, TaskRun, TaskState
from pipelab.hooks import RunHook


class BrokenHook(RunHook):
    """Raises from every lifecycle event."""

    def on_run_start(self, ctx: RunContext) -> None:
        raise OSError("run start")

    def on_task_start(self, ctx: RunContext, task: Task) -> None:
        raise OSError("task start")

    def on_task_end(self, ctx: RunContext, record: TaskRun) -> None:
        raise OSError("task end")

    def on_run_end(self, result: RunResult) -> None:
        raise OSError("run end")


class CountingHook(RunHook):
    def __init__(self) -> None:
        self.finished: list[str] = []

    def on_task_end(self, ctx: RunContext, record: TaskRun) -> None:
        self.finished.append(record.name)


def failing_pipeline() -> Pipeline:
    pipeline = Pipeline("failing")

    @pipeline.task
    def ok() -> int:
        return 1

    @pipeline.task
    def broken(ok: int) -> int:
        raise ValueError("boom")

    @pipeline.task
    def skipped(broken: int) -> int:
        return broken

    return pipeline


def test_a_failing_hook_does_not_change_the_run(caplog: pytest.LogCaptureFixture) -> None:
    healthy = CountingHook()
    with caplog.at_level(logging.ERROR, logger="pipelab"):
        result = failing_pipeline().run(hooks=[BrokenHook(), healthy])

    assert {name: record.state for name, record in result.task_runs.items()} == {
        "ok": TaskState.SUCCEEDED,
        "broken": TaskState.FAILED,
        "skipped": TaskState.SKIPPED,
    }
    assert healthy.finished == ["ok", "broken", "skipped"]


def test_hook_failures_are_logged_with_their_traceback(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger="pipelab"):
        failing_pipeline().run(targets=["ok"], hooks=[BrokenHook()])

    assert len(caplog.records) == 4  # run start, task start, task end, run end
    assert all("BrokenHook" in record.getMessage() for record in caplog.records)
    assert all(record.exc_info for record in caplog.records)


def test_interrupting_a_hook_still_stops_the_run() -> None:
    class Interrupted(RunHook):
        def on_run_start(self, ctx: RunContext) -> None:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        failing_pipeline().run(hooks=[Interrupted()])
