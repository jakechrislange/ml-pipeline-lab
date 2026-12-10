"""The pipeline catalog.

Every public module in this package that defines a module-level ``pipeline`` is
discoverable by its module name. Adding a pipeline means adding one file here; the
CLI and the catalog contract tests pick it up automatically.
"""

from __future__ import annotations

import importlib
import pkgutil

from pipelab.core.pipeline import Pipeline


def available() -> list[str]:
    """Names of all pipelines in the catalog."""
    return sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))


def load(name: str) -> Pipeline:
    """Import and return the pipeline called ``name``."""
    if name not in available():
        raise LookupError(f"no pipeline named {name!r}; available: {', '.join(available())}")
    module = importlib.import_module(f"{__name__}.{name}")
    pipeline = getattr(module, "pipeline", None)
    if not isinstance(pipeline, Pipeline):
        raise TypeError(f"module {module.__name__} must define a module-level `pipeline`")
    return pipeline
