# CLAUDE.md

Guidance for Claude Code sessions in this repository.

## What this is

A learning project: a from-scratch DAG engine (`pipelab`) plus a catalog of ML
pipelines built on it. The aim is understanding, so explain the *why* behind designs
and trade-offs as you work, and prefer building a mechanism ourselves over reaching
for a library that hides it. The engine (`src/pipelab` outside `pipelines/`) stays
standard-library only.

Read `docs/architecture.md` before changing the engine.

## Commands

```bash
make setup      # .venv + editable install with [ml,dev] extras + pre-commit hooks
make check      # ruff lint, ruff format --check, mypy (strict, src/), pytest
make format     # apply fixes and formatting
.venv/bin/pipelab show <pipeline>    # inspect a pipeline
.venv/bin/pipelab run <pipeline> --set key=value --target task
```

`make check` must pass before every commit.

## This repository is public

- Never commit secrets, credentials, tokens, `.env` files, personal information,
  or data files. Datasets are loaded from libraries or downloaded at run time into
  gitignored directories (`data/`, `artifacts/`, `runs/`).
- Never put plans, roadmaps, backlogs or future intentions in tracked files. Code,
  docs and commit messages describe what exists and why, not what is coming.
- Private working notes live in the gitignored `notes/` directory. Read
  `notes/README.md` at the start of a session if it exists, and update it at the end.
  Never copy its contents into tracked files.

## Conventions

- **Types:** full annotations; `mypy --strict` must pass on `src/`.
- **Docstrings:** every public class and function, and every pipeline task (a catalog
  test enforces the last). Explain intent and constraints, not the obvious.
- **Tests** mirror `src/pipelab` under `tests/`. Engine features need unit tests;
  pipelines need behavioural tests (e.g. "the model beats the baseline", "no leakage").
- **Determinism:** anything random takes a `seed` config value.
- **Extension over modification:** new executors subclass `Executor`, new observers
  subclass `RunHook`, new pipelines are new modules in `pipelab/pipelines/`.
- **Decisions:** a significant design choice gets an ADR in `docs/decisions/`; a new
  concept gets a section in `docs/concepts/`.
- **Commits:** small and focused, [Conventional Commits](https://www.conventionalcommits.org/)
  style (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`), imperative mood.
- **Branches:** one branch and pull request per change; `main` stays green.
