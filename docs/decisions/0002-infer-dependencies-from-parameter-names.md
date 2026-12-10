# 0002. Infer dependencies from parameter names

- Status: Accepted
- Date: 2026-12-09

## Context

A pipeline's dependencies can be declared explicitly (`b.set_upstream(a)`, `a >> b`)
or inferred from how data flows between steps. Explicit declarations duplicate
information already in the code and can drift from it: a step can be ordered after
another without using its output, or use an output without being ordered after it.

## Decision

A task's inputs are its function parameters. A parameter named after another task
receives that task's output, which creates an edge; any other parameter is a config
value. Dependencies are resolved when the DAG is built, so declaration order is
irrelevant. Positional-only parameters, `*args` and `**kwargs` are rejected because
they cannot be matched by name.

## Consequences

- The graph cannot disagree with the data flow, and tasks remain ordinary functions
  that can be called and unit-tested directly.
- Task names and config names share one namespace. A typo in a parameter name turns
  an intended dependency into a missing config value; the error message points this
  out.
- A config name means one value pipeline-wide, so tasks sharing a name must agree on
  its default.
- Renaming a task renames an edge, so a rename touches every consumer.
