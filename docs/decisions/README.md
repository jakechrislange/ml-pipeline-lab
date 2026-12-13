# Architecture decision records

Each record captures one significant design decision: the context, what was decided,
and what follows from it. Records are numbered and never rewritten after they are
accepted; a later decision that changes course supersedes an earlier one and links
back to it.

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-build-the-engine-from-scratch.md) | Build the DAG engine from scratch | Accepted |
| [0002](0002-infer-dependencies-from-parameter-names.md) | Infer dependencies from parameter names | Accepted |
| [0003](0003-separate-scheduling-from-observation.md) | Separate scheduling from observation | Accepted |
| [0004](0004-give-each-task-its-own-copy-of-its-inputs.md) | Give each task its own copy of its inputs | Accepted |
| [0005](0005-contain-hook-errors.md) | Contain hook errors | Accepted |

## Template

```markdown
# NNNN. Title in the imperative

- Status: Proposed | Accepted | Superseded by NNNN
- Date: YYYY-MM-DD

## Context
What forces are at play? What problem needs a decision?

## Decision
What we will do, stated plainly.

## Consequences
What becomes easier, what becomes harder, and what we will need to watch.
```
