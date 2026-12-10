import pytest

from pipelab import RunResult

pytest.importorskip("sklearn")

from pipelab.pipelines.iris import pipeline


@pytest.fixture(scope="module")
def result() -> RunResult:
    run = pipeline.run()
    run.raise_for_failure()
    return run


def test_model_beats_the_baseline(result: RunResult) -> None:
    logreg, baseline = result.output("logreg_metrics"), result.output("baseline_metrics")
    assert logreg["accuracy"] > 0.85
    assert logreg["accuracy"] > baseline["accuracy"] + 0.3


def test_scaler_sees_only_training_rows(result: RunResult) -> None:
    split, scaler = result.output("split"), result.output("scaler")
    assert scaler.n_samples_seen_ == len(split.X_train)


def test_split_is_stratified_and_sized_by_config() -> None:
    split = pipeline.run({"test_size": 0.2}, targets=["split"]).output("split")
    assert len(split.X_test) == 30
    assert split.y_test.value_counts().nunique() == 1  # equal count per class


def test_same_seed_gives_same_metrics() -> None:
    first = pipeline.run({"seed": 7}).output("logreg_metrics")
    second = pipeline.run({"seed": 7}).output("logreg_metrics")
    assert first == second
