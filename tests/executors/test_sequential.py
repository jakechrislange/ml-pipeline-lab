from typing import Any

import pytest

from pipelab import Pipeline, RunContext, RunFailedError, RunResult, Task, TaskRun, TaskState
from pipelab.hooks import RunHook


def branching_pipeline(*, fail: bool) -> Pipeline:
    """source -> broken -> after_broken, and an independent source -> healthy branch."""
    pipeline = Pipeline("branching")

    @pipeline.task
    def source() -> int:
        return 1

    @pipeline.task
    def broken(source: int) -> int:
        if fail:
            raise RuntimeError("boom")
        return source

    @pipeline.task
    def after_broken(broken: int) -> int:
        return broken

    @pipeline.task
    def healthy(source: int) -> int:
        return source + 1

    return pipeline


def test_failure_skips_dependents_but_runs_independent_branches() -> None:
    result = branching_pipeline(fail=True).run()

    assert not result.succeeded
    assert result.tasks_in(TaskState.FAILED) == ["broken"]
    assert result.tasks_in(TaskState.SKIPPED) == ["after_broken"]
    assert result.task_runs["after_broken"].skipped_because == ("broken",)
    assert result.output("healthy") == 2
    assert "boom" in result.task_runs["broken"].format_error()


def test_missing_output_explains_why() -> None:
    result = branching_pipeline(fail=True).run()
    with pytest.raises(KeyError, match="skipped"):
        result.output("after_broken")


def test_raise_for_failure_chains_the_task_error() -> None:
    result = branching_pipeline(fail=True).run()
    with pytest.raises(RunFailedError, match="broken") as info:
        result.raise_for_failure()
    assert isinstance(info.value.__cause__, RuntimeError)


def test_successful_run_records_every_task() -> None:
    result = branching_pipeline(fail=False).run()
    assert result.succeeded
    result.raise_for_failure()
    assert all(r.duration_s is not None for r in result.task_runs.values())
    assert "succeeded" in result.summary()


def test_targets_run_only_their_ancestors() -> None:
    result = branching_pipeline(fail=False).run(targets=["healthy"])
    assert list(result.task_runs) == ["source", "healthy"]


class RecordingHook(RunHook):
    def __init__(self) -> None:
        self.events: list[tuple[str, Any]] = []

    def on_run_start(self, ctx: RunContext) -> None:
        self.events.append(("run_start", ctx.pipeline.name))

    def on_task_start(self, ctx: RunContext, task: Task) -> None:
        self.events.append(("task_start", task.name))

    def on_task_end(self, ctx: RunContext, record: TaskRun) -> None:
        self.events.append(("task_end", (record.name, record.state)))

    def on_run_end(self, result: RunResult) -> None:
        self.events.append(("run_end", result.succeeded))


def test_hooks_see_every_lifecycle_event_in_order() -> None:
    hook = RecordingHook()
    branching_pipeline(fail=True).run(targets=["after_broken"], hooks=[hook])
    assert hook.events == [
        ("run_start", "branching"),
        ("task_start", "source"),
        ("task_end", ("source", TaskState.SUCCEEDED)),
        ("task_start", "broken"),
        ("task_end", ("broken", TaskState.FAILED)),
        ("task_end", ("after_broken", TaskState.SKIPPED)),
        ("run_end", False),
    ]
