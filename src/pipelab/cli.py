"""Command-line interface: ``pipelab list | show | graph | run``."""

from __future__ import annotations

import argparse
import ast
import logging
import sys
from collections.abc import Sequence
from typing import Any

from pipelab import pipelines
from pipelab.core.pipeline import Pipeline, PipelineError
from pipelab.core.run import TaskState
from pipelab.hooks import LoggingHook

EXIT_OK, EXIT_RUN_FAILED, EXIT_USAGE = 0, 1, 2


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.command == "list":
        return _list()
    try:
        pipeline = pipelines.load(args.pipeline)
    except LookupError as exc:
        return _usage_error(str(exc))
    except ModuleNotFoundError as exc:
        return _usage_error(f"{exc}. Install the ML extras with: pip install -e '.[ml]'")

    try:
        if args.command == "show":
            return _show(pipeline)
        if args.command == "graph":
            print(pipeline.to_mermaid(args.direction))
            return EXIT_OK
        return _run(pipeline, dict(args.overrides), args.targets)
    except PipelineError as exc:
        return _usage_error(str(exc))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pipelab", description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    commands.add_parser("list", help="list available pipelines")

    show = commands.add_parser("show", help="describe a pipeline's tasks, layers and config")
    show.add_argument("pipeline")

    graph = commands.add_parser("graph", help="print a pipeline's DAG as a Mermaid diagram")
    graph.add_argument("pipeline")
    graph.add_argument("--direction", default="TD", choices=["TD", "LR"])

    run = commands.add_parser("run", help="run a pipeline")
    run.add_argument("pipeline")
    run.add_argument(
        "--set",
        dest="overrides",
        action="append",
        type=_parse_override,
        default=[],
        metavar="KEY=VALUE",
        help="override a config value (repeatable); values are parsed as Python literals",
    )
    run.add_argument(
        "--target",
        dest="targets",
        action="append",
        metavar="TASK",
        help="run only this task and what it depends on (repeatable)",
    )
    return parser


def _parse_override(item: str) -> tuple[str, Any]:
    key, sep, raw = item.partition("=")
    if not sep or not key.strip():
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE, got {item!r}")
    try:
        value = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        value = raw
    return key.strip(), value


def _list() -> int:
    for name in pipelines.available():
        print(name)
    return EXIT_OK


def _show(pipeline: Pipeline) -> int:
    dag = pipeline.build_dag()
    width = max(len(name) for name in pipeline.tasks)
    print(f"{pipeline.name}: {pipeline.description}\n")
    print(f"Tasks ({len(dag)}) in execution order:")
    for name in dag.topological_sort():
        deps = ", ".join(dag.upstream(name)) or "-"
        print(f"  {name:<{width}}  <- {deps}")
    print("\nLayers (tasks in the same layer are independent and could run in parallel):")
    for depth, layer in enumerate(dag.layers()):
        print(f"  {depth}: {', '.join(layer)}")
    print("\nConfig:")
    params = pipeline.config_parameters()
    for key, param in params.items():
        default = "<required>" if param.required else repr(param.default)
        print(f"  {key} = {default}  (used by {', '.join(param.used_by)})")
    if not params:
        print("  (none)")
    return EXIT_OK


def _run(pipeline: Pipeline, overrides: dict[str, Any], targets: list[str] | None) -> int:
    result = pipeline.run(overrides, targets=targets, hooks=[LoggingHook()])
    print()
    print(result.summary())
    for name in result.tasks_in(TaskState.FAILED):
        print(f"\n--- {name} failed ---\n{result.task_runs[name].format_error()}", file=sys.stderr)

    planned = pipeline.plan(targets)
    for name in planned.leaves():
        if name in result.outputs:
            print(f"\n[{name}]\n{_render(result.outputs[name])}")
    return EXIT_OK if result.succeeded else EXIT_RUN_FAILED


def _render(value: Any, limit: int = 2_000) -> str:
    text = value if isinstance(value, str) else repr(value)
    return text if len(text) <= limit else text[:limit] + " ..."


def _usage_error(message: str) -> int:
    print(f"pipelab: error: {message}", file=sys.stderr)
    return EXIT_USAGE
