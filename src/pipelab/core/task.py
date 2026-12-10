"""Tasks: named units of work that wrap plain Python functions."""

from __future__ import annotations

import inspect
import keyword
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

_UNSUPPORTED_PARAMETERS = {
    inspect.Parameter.POSITIONAL_ONLY: "positional-only parameters",
    inspect.Parameter.VAR_POSITIONAL: "*args",
    inspect.Parameter.VAR_KEYWORD: "**kwargs",
}


@dataclass(frozen=True)
class Task:
    """A named unit of work in a pipeline.

    A task wraps an ordinary function, and each of the function's parameters is an
    input that the pipeline resolves *by name*: a parameter named after another task
    receives that task's output, and any other parameter is read from the run
    configuration. Inputs must therefore be plain named parameters.
    """

    name: str
    fn: Callable[..., Any]
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name.isidentifier() or keyword.iskeyword(self.name):
            raise ValueError(f"task name {self.name!r} must be a valid Python identifier")
        for parameter in self.parameters:
            if parameter.kind in _UNSUPPORTED_PARAMETERS:
                kind = _UNSUPPORTED_PARAMETERS[parameter.kind]
                raise TypeError(
                    f"task {self.name!r}: {kind} are not supported because inputs are "
                    "matched by name; use plain named parameters instead"
                )

    @classmethod
    def from_function(cls, fn: Callable[..., Any], *, name: str | None = None) -> Task:
        """Build a task from ``fn``, using its name and the first line of its docstring."""
        doc = inspect.getdoc(fn)
        summary = doc.strip().splitlines()[0] if doc else ""
        return cls(name=name or fn.__name__, fn=fn, description=summary)

    @property
    def parameters(self) -> tuple[inspect.Parameter, ...]:
        """The wrapped function's parameters, in declaration order."""
        return tuple(inspect.signature(self.fn).parameters.values())

    def __call__(self, **inputs: Any) -> Any:
        return self.fn(**inputs)
