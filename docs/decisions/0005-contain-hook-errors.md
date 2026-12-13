# 0005. Contain hook errors

- Status: Accepted
- Date: 2026-12-13

## Context

[ADR 0003](0003-separate-scheduling-from-observation.md) says hooks must not change
execution, but nothing enforced it for errors. An exception in a hook left the executor
at once: the remaining tasks never ran, the results of finished tasks were lost, and
other hooks missed the event. A full disk under a logging hook could discard a long
training run.

## Decision

Executors deliver every event through `notify`, which catches an `Exception` from a
hook, logs it with its traceback at `ERROR` level, and moves on to the next hook. The
failing hook keeps receiving later events, since the cause may be temporary.
`KeyboardInterrupt` and other non-`Exception` signals still stop the run.

## Consequences

- An error in a hook cannot change which tasks run, their results, or what other hooks see.
- A broken hook does not fail the run, so its error must be noticed in the log. Python
  prints `ERROR` messages to stderr even when logging is not configured.
- A hook is the wrong place for work a run depends on. If failing to do something should
  fail the run, it belongs in a task.
