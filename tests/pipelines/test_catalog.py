"""Contract tests every pipeline in the catalog must pass. New pipelines get them for free."""

import pytest

from pipelab import pipelines

pytest.importorskip("sklearn")


@pytest.mark.parametrize("name", pipelines.available())
def test_pipeline_loads_and_builds_a_valid_dag(name: str) -> None:
    pipeline = pipelines.load(name)
    assert pipeline.name == name
    assert len(pipeline.build_dag()) == len(pipeline.tasks) > 0


@pytest.mark.parametrize("name", pipelines.available())
def test_every_task_is_documented(name: str) -> None:
    undocumented = [t.name for t in pipelines.load(name).tasks.values() if not t.description]
    assert undocumented == []


@pytest.mark.parametrize("name", pipelines.available())
def test_default_config_is_complete(name: str) -> None:
    pipelines.load(name).resolve_config()


def test_unknown_pipeline_is_a_lookup_error() -> None:
    with pytest.raises(LookupError, match="available"):
        pipelines.load("does_not_exist")
