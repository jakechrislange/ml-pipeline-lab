# 0001. Build the DAG engine from scratch

- Status: Accepted
- Date: 2026-12-09

## Context

The project exists to build a working understanding of how ML pipelines are designed
and executed. Mature orchestrators (Airflow, Dagster, Prefect, Kedro and others)
solve the problem well, but they hide the mechanics that matter most for that
understanding: how a dependency graph is built and validated, how a scheduler decides
what can run, how failures propagate, and where caching and parallelism fit.

## Decision

Write a small orchestration engine, `pipelab`, using only the Python standard library.
Keep the engine readable over feature-complete, and keep ML libraries out of it:
they are used only inside pipelines.

## Consequences

- Every mechanism is visible and testable in a few hundred lines of code.
- Features that orchestrators provide for free (parallelism, caching, scheduling,
  persistence) must be built deliberately, which is the point.
- The engine is not intended for production use. Comparing it with established
  orchestrators is a way to check our design choices against theirs.
