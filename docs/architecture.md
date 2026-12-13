# Architecture

`pipelab` is split into layers that each answer one question.

| Layer | Question it answers | Knows about |
| --- | --- | --- |
| `core.graph.DAG` | What depends on what, and in which orders can things run? | Node names and edges only |
| `core.task.Task` | What does one step do, and what does it need? | A function and its parameters |
| `core.pipeline.Pipeline` | Which steps exist, how are they wired, is this config valid? | Tasks, the DAG, config |
| `executors.Executor` | When and where does each step actually run? | A planned DAG and a run context |
| `hooks.RunHook` | What should happen around a run (logging, tracking, alerts)? | Lifecycle events |
| `pipelines` catalog | Which pipelines exist? | Modules that define `pipeline` |

The graph imports nothing from the other layers. `core` knows executors and hooks only by
their interfaces, apart from `Pipeline.run` using `SequentialExecutor` when no executor
is given.

## The life of a run

```mermaid
sequenceDiagram
    participant U as Caller
    participant P as Pipeline
    participant E as Executor
    participant H as Hooks
    participant T as Task

    U->>P: run(config, targets)
    P->>E: run(pipeline, config, targets, hooks)
    E->>P: plan(targets) → DAG
    E->>P: resolve_config(config) (fails fast on bad config)
    E->>H: on_run_start
    loop every task, in an order the DAG allows
        E->>H: on_task_start
        E->>T: call with copies of upstream outputs + config
        E->>H: on_task_end (succeeded / failed / skipped)
    end
    E->>H: on_run_end
    E-->>U: RunResult
```

1. **Plan.** The pipeline builds its DAG from task parameter names. With targets, it
   keeps only the targets and their ancestors.
2. **Validate.** Config is checked against what the planned tasks need before any
   task runs. Unknown keys and missing required values are errors.
3. **Execute.** The executor calls tasks so that each starts only after its
   dependencies succeed. Task exceptions are captured, not raised; dependents of a
   failed task are marked skipped, and independent branches carry on.
4. **Report.** A `RunResult` holds per-task records (state, timing, error) and the
   outputs of successful tasks.

## Extension points

Each extension point is a small interface with one simple implementation, so a new
capability can be added beside the existing one rather than rewriting it.

### Add a pipeline

Create `src/pipelab/pipelines/<name>.py` with a module-level `pipeline = Pipeline("<name>")`.
The CLI discovers it automatically, and `tests/pipelines/test_catalog.py` runs its
contract tests (builds a valid DAG, every task documented, default config complete).
Add a `tests/pipelines/test_<name>.py` for behaviour specific to it.

### Add an executor

Subclass `pipelab.executors.Executor` and implement `_execute(ctx)`. Use the helpers in
`executors/base.py` (`run_task`, `skip_task`, `notify`) so input copying, timing, error
capture and hook calls stay consistent. Results must match `SequentialExecutor` for any
pipeline; the sequential executor is the reference behaviour.

### Add a hook

Subclass `pipelab.hooks.RunHook` and override the events you need. Hooks observe; they
must not change which tasks run or what they return. Anything that needs to alter
execution belongs in an executor. An exception in a hook is logged and the run continues.

## Invariants

- A `DAG` is always acyclic; `add_edge` rejects cycles and leaves the graph unchanged.
- Wherever ordering is otherwise arbitrary, declaration order wins, so runs are
  deterministic.
- A config name means one value across the whole pipeline; tasks sharing it must agree
  on its default.
- Each task works on its own copy of its inputs, so modifying one in place never affects
  another task.
- An error in a hook never changes the outcome of a run.
- The engine has no third-party dependencies. ML libraries are used only by pipelines.
