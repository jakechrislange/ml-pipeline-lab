# 0003. Separate scheduling from observation

- Status: Accepted
- Date: 2026-12-09

## Context

Running a pipeline involves two kinds of concern. Some decide *what runs and when*:
ordering, parallelism, failure handling. Others only *watch*: logging, timing,
metrics, tracking, notifications. Mixing them makes each executor reimplement the
watching, and makes it easy for a logging change to alter execution by accident.

## Decision

- An `Executor` owns scheduling. The base class handles everything shared (planning,
  config validation, hook calls, building the `RunResult`); subclasses implement only
  `_execute`.
- A `RunHook` owns observation. Hooks receive lifecycle events (`on_run_start`,
  `on_task_start`, `on_task_end`, `on_run_end`) and must not change execution.
- Task exceptions are captured into the task's record rather than raised. The
  executor decides the consequence: the reference behaviour is to skip descendants of
  a failed task and keep running independent branches. Callers that want an exception
  use `RunResult.raise_for_failure()`.

## Consequences

- New executors and new hooks can be added independently, and every hook works with
  every executor.
- `SequentialExecutor` is the reference: other executors should produce the same
  results and states for the same pipeline.
- Because failures do not raise by default, callers must check `RunResult.succeeded`.
  The CLI exits non-zero when a run fails.
