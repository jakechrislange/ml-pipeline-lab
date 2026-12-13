# DAGs for pipelines

A **directed acyclic graph** is a set of nodes joined by one-way edges, with no path
that leads from a node back to itself. Pipelines are naturally DAGs: each step
consumes the outputs of earlier steps, and nothing can depend on its own result.

- **Directed** because dependency has a direction: `split` needs `validated_data`,
  not the other way round.
- **Acyclic** because a cycle would mean a step needs its own output before it can
  start. No execution order could satisfy that, so `pipelab` rejects cycles as soon
  as an edge would create one (`DAG.add_edge`) and reports the loop it found.

## Data dependencies define the graph

In `pipelab`, an edge exists because a task *uses* another task's output: the
parameter `split` in `def scaler(split)` is the edge `split -> scaler`. This is a
*data* dependency. Some orchestrators also let you declare pure *ordering*
dependencies ("run B after A" with no data passed); those are easy to get wrong
because nothing checks that the order reflects a real need. See
[ADR 0002](../decisions/0002-infer-dependencies-from-parameter-names.md).

The graph is only trustworthy if those edges are the *only* way tasks affect each other.
If a task could modify data that a sibling also reads, the two would be linked with no
edge to show it, and the result would depend on which ran first. `pipelab` gives each
task its own copy of its inputs to rule that out. See
[ADR 0004](../decisions/0004-give-each-task-its-own-copy-of-its-inputs.md).

## Topological order

A **topological order** lists the nodes so that every edge points forward. Any such
order is a valid sequential schedule, and most graphs have many.

`DAG.topological_sort` uses **Kahn's algorithm**:

1. Count each node's incoming edges (its *in-degree*).
2. Every node with in-degree 0 is ready. Take one (`pipelab` takes the earliest
   declared) and append it to the order.
3. "Remove" it: decrement the in-degree of each node it points to. Any that reach 0
   become ready.
4. Repeat until nothing is ready. If some nodes were never reached, they sit on a
   cycle.

The ready set in Kahn's algorithm is exactly what a scheduler tracks at run time:
tasks whose dependencies have all finished. A parallel executor is, at heart, Kahn's
algorithm with several workers popping from the ready set.

## Layers, depth and parallelism

`DAG.layers` puts each node at its **depth**: the length of the longest path from any
root to it. Nodes in the same layer never depend on each other.

```
$ pipelab show iris
...
  5: train_features, test_features
  6: baseline_model, logreg_model
  7: baseline_metrics, logreg_metrics
```

Two consequences matter for pipeline design:

- **Width** (the largest layer) bounds how much parallelism can help.
- **Depth** (the number of layers) is the minimum number of sequential steps no
  matter how many workers you add. The heaviest path through the graph, weighting
  nodes by run time, is the **critical path**: making anything off it faster does
  not shorten the run.

Layer-by-layer execution is simple but wasteful: a fast task in layer 6 waits for
the slowest task in layer 5 even when its own inputs are ready. Ready-set scheduling
avoids that.

## Partial runs

To produce one output you need that node and its **ancestors**, nothing else. That
is `Pipeline.plan(targets)`, the induced **subgraph** on those nodes, and it is
what `pipelab run iris --target logreg_metrics` executes. The mirror image is
**descendants**: when a task's code or input changes, everything downstream of it is
stale.

## Failure propagation

If a task fails, its descendants cannot run, since their inputs do not exist. Tasks
that do not descend from the failure still can. `SequentialExecutor` marks the
descendants *skipped* and runs everything else, so one run reports every independent
problem instead of stopping at the first.

## Where this lives in the code

| Concept | Code |
| --- | --- |
| Cycle detection on insert | `DAG.add_edge`, `DAG._path` |
| Kahn's algorithm | `DAG.topological_sort` |
| Depth / layers | `DAG.layers` |
| Ancestors, descendants, subgraphs | `DAG.ancestors`, `DAG.descendants`, `DAG.subgraph` |
| Partial runs | `Pipeline.plan` |
| Input isolation | `run_task` in `executors/base.py` |
| Failure propagation | `SequentialExecutor._execute` |
