# ml-pipeline-lab

A from-scratch DAG engine, `pipelab`, and a growing collection of machine-learning
pipelines built on it. The goal is to understand how ML pipelines are designed,
scheduled and run by building the moving parts directly instead of treating an
orchestrator as a black box.

The engine is small and standard-library only. Each piece (graph, tasks, executors,
hooks) is written to be read.

## Quick start

Requires Python 3.12+.

```bash
make setup                 # creates .venv, installs everything, installs git hooks
source .venv/bin/activate

pipelab list               # pipelines in the catalog
pipelab show iris          # tasks, dependencies, parallel layers, config
pipelab run iris           # run end to end
pipelab run iris --set regularization=0.1 --set test_size=0.3
pipelab run iris --target logreg_metrics   # run one task plus what it needs
pipelab graph iris         # Mermaid diagram of the DAG
```

## Defining a pipeline

Tasks are plain functions. **A parameter named after another task receives that
task's output**; any other parameter is a config value. The graph is inferred from
those names, so there is no separate wiring to keep in sync.

```python
from pipelab import Pipeline

pipeline = Pipeline("example")


@pipeline.task
def numbers(count: int = 5) -> list[int]:  # `count` comes from config
    return list(range(count))


@pipeline.task
def squares(numbers: list[int]) -> list[int]:  # depends on `numbers`
    return [n * n for n in numbers]


@pipeline.task
def total(numbers: list[int], squares: list[int]) -> int:
    return sum(numbers) + sum(squares)


result = pipeline.run({"count": 4})
result.output("total")  # 20
print(result.summary())
```

## The iris pipeline

The first pipeline in the catalog is deliberately small but complete: validation,
duplicate removal, a leak-free train/test split, feature scaling, a baseline and a real
model, and evaluation.

```mermaid
flowchart TD
    n0["raw_data"]
    n1["validated_data"]
    n2["deduplicated_data"]
    n3["split"]
    n4["scaler"]
    n5["train_features"]
    n6["test_features"]
    n7["baseline_model"]
    n8["logreg_model"]
    n9["baseline_metrics"]
    n10["logreg_metrics"]
    n11["report"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n3 --> n5
    n3 --> n6
    n4 --> n5
    n4 --> n6
    n5 --> n7
    n5 --> n8
    n6 --> n9
    n6 --> n10
    n7 --> n9
    n8 --> n10
    n9 --> n11
    n10 --> n11
```

## How it fits together

| Component | Module | Responsibility |
| --- | --- | --- |
| `DAG` | `pipelab.core.graph` | Nodes and edges; cycle detection, topological sort, layers, subgraphs |
| `Task` | `pipelab.core.task` | Wraps a function; its parameters are its inputs |
| `Pipeline` | `pipelab.core.pipeline` | Collects tasks, infers the DAG, validates config, plans runs |
| `Executor` | `pipelab.executors` | Decides how ready tasks are scheduled (`SequentialExecutor` today) |
| `RunHook` | `pipelab.hooks` | Observes a run's lifecycle (logging today) without changing it |
| Catalog | `pipelab.pipelines` | Every module defining a `pipeline` is discovered by name |

See [docs/architecture.md](docs/architecture.md) for how these interact, and
[docs/concepts/dags.md](docs/concepts/dags.md) for the graph theory underneath.
[docs/concepts/leakage.md](docs/concepts/leakage.md) covers data leakage and how the iris
pipeline guards against it.
Significant design choices are recorded in [docs/decisions](docs/decisions/).

## Project layout

```
src/pipelab/
  core/          graph, task, pipeline, run records
  executors/     scheduling strategies
  hooks/         run observers
  pipelines/     the pipeline catalog
  cli.py         `pipelab` command
tests/           mirrors src/pipelab
docs/            concepts, architecture, decision records
```

## Development

```bash
make check      # lint, format check, type-check, tests: the same gates as CI
make format     # apply lint fixes and formatting
make help       # all targets
```

Pre-commit hooks lint and format code, block large files and private keys, and scan
for secrets with [gitleaks](https://github.com/gitleaks/gitleaks). CI runs the same
checks on Python 3.12 and 3.13 for every push and pull request.

## License

[MIT](LICENSE)
