"""Executors decide how a planned DAG is scheduled and run."""

from pipelab.executors.base import Executor
from pipelab.executors.sequential import SequentialExecutor

__all__ = ["Executor", "SequentialExecutor"]
