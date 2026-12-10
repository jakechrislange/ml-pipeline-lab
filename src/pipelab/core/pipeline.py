"""Pipelines: named collections of tasks whose data dependencies form a DAG."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, TypeVar, overload

from pipelab.core.graph import DAG
from pipelab.core.task import Task

if TYPE_CHECKING:
    from pipelab.core.run import RunResult
    from pipelab.executors.base import Executor
    from pipelab.hooks.base import RunHook

F = TypeVar("F", bound=Callable[..., Any])


class PipelineError(Exception):
    """A pipeline is defined or used incorrectly."""


class ConfigError(PipelineError):
    """A run configuration does not match what the pipeline needs."""


@dataclass(frozen=True)
class ConfigParameter:
    """A task input supplied by run configuration rather than by another task."""

    name: str
    default: Any
    used_by: tuple[str, ...]

    @property
    def required(self) -> bool:
        return self.default is inspect.Parameter.empty


class Pipeline:
    """A named set of tasks. The edges of its DAG are inferred from task parameters.

    Example::

        pipeline = Pipeline("demo")

        @pipeline.task
        def numbers(count: int = 3) -> list[int]:
            return list(range(count))

        @pipeline.task
        def total(numbers: list[int]) -> int:  # depends on the `numbers` task
            return sum(numbers)

        pipeline.run({"count": 5}).output("total")  # 10

    Declaration order does not matter: dependencies are resolved when the DAG is built.
    """

    def __init__(self, name: str, description: str = "") -> None:
        self.name = name
        self.description = description
        self._tasks: dict[str, Task] = {}

    def __repr__(self) -> str:
        return f"Pipeline({self.name!r}, tasks={len(self._tasks)})"

    # -- definition ---------------------------------------------------------------

    @overload
    def task(self, fn: F, /) -> F: ...
    @overload
    def task(self, fn: None = None, /, *, name: str | None = None) -> Callable[[F], F]: ...
    def task(self, fn: F | None = None, /, *, name: str | None = None) -> F | Callable[[F], F]:
        """Register a function as a task: ``@pipeline.task`` or ``@pipeline.task(name=...)``.

        The function is returned unchanged, so it stays directly callable and testable.
        """

        def register(function: F) -> F:
            self.add_task(Task.from_function(function, name=name))
            return function

        return register if fn is None else register(fn)

    def add_task(self, task: Task) -> None:
        if task.name in self._tasks:
            raise PipelineError(f"pipeline {self.name!r} already has a task named {task.name!r}")
        self._tasks[task.name] = task

    @property
    def tasks(self) -> Mapping[str, Task]:
        """Read-only view of the tasks, in declaration order."""
        return MappingProxyType(self._tasks)

    # -- structure ----------------------------------------------------------------

    def dependencies(self, task_name: str) -> list[str]:
        """The tasks whose outputs ``task_name`` consumes."""
        return [p.name for p in self._task(task_name).parameters if p.name in self._tasks]

    def build_dag(self) -> DAG:
        """Build the dependency graph.

        Raises:
            CycleError: if tasks depend on each other in a loop.
        """
        dag = DAG()
        for name in self._tasks:
            dag.add_node(name)
        for name in self._tasks:
            for dependency in self.dependencies(name):
                dag.add_edge(dependency, name)
        return dag

    def plan(self, targets: Iterable[str] | None = None) -> DAG:
        """The part of the DAG needed to produce ``targets`` (default: everything)."""
        dag = self.build_dag()
        if targets is None:
            return dag
        needed: set[str] = set()
        for target in targets:
            self._task(target)
            needed.add(target)
            needed.update(dag.ancestors(target))
        return dag.subgraph(needed)

    def config_parameters(self, tasks: Iterable[str] | None = None) -> dict[str, ConfigParameter]:
        """Inputs that come from configuration, for ``tasks`` (default: every task).

        A name shared by several tasks is one configuration value, so every task that
        declares it must agree on its default.
        """
        names = list(self._tasks) if tasks is None else list(tasks)
        defaults: dict[str, Any] = {}
        users: dict[str, list[str]] = {}
        for task_name in names:
            for parameter in self._task(task_name).parameters:
                if parameter.name in self._tasks:
                    continue
                key = parameter.name
                if key in defaults and defaults[key] != parameter.default:
                    raise PipelineError(
                        f"config parameter {key!r} has conflicting defaults in tasks "
                        f"{users[key][0]!r} and {task_name!r}; give it the same default "
                        "everywhere, or none"
                    )
                defaults.setdefault(key, parameter.default)
                users.setdefault(key, []).append(task_name)
        return {key: ConfigParameter(key, defaults[key], tuple(users[key])) for key in defaults}

    def resolve_config(
        self,
        overrides: Mapping[str, Any] | None = None,
        *,
        tasks: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        """Merge ``overrides`` with defaults for ``tasks``, validating before anything runs.

        Raises:
            ConfigError: for unknown keys (usually typos) or missing required values.
        """
        overrides = dict(overrides or {})
        known = self.config_parameters()
        unknown = sorted(set(overrides) - set(known))
        if unknown:
            raise ConfigError(
                f"unknown config key(s) for pipeline {self.name!r}: {', '.join(unknown)} "
                f"(known: {', '.join(sorted(known)) or 'none'})"
            )
        needed = known if tasks is None else self.config_parameters(tasks)
        missing = [key for key, p in needed.items() if p.required and key not in overrides]
        if missing:
            details = "; ".join(
                f"{key!r} (used by {', '.join(needed[key].used_by)})" for key in missing
            )
            raise ConfigError(
                f"missing required config: {details}. If an input was meant to be another "
                "task's output, check that the parameter name matches the task name."
            )
        return {key: overrides.get(key, p.default) for key, p in needed.items()}

    # -- execution ----------------------------------------------------------------

    def run(
        self,
        config: Mapping[str, Any] | None = None,
        *,
        targets: Iterable[str] | None = None,
        executor: Executor | None = None,
        hooks: Sequence[RunHook] = (),
    ) -> RunResult:
        """Run the pipeline (or just what ``targets`` need) and return the result."""
        if executor is None:
            from pipelab.executors.sequential import SequentialExecutor

            executor = SequentialExecutor()
        return executor.run(self, config, targets=targets, hooks=hooks)

    def to_mermaid(self, direction: str = "TD") -> str:
        return self.build_dag().to_mermaid(direction)

    def _task(self, name: str) -> Task:
        try:
            return self._tasks[name]
        except KeyError:
            raise PipelineError(f"pipeline {self.name!r} has no task named {name!r}") from None
