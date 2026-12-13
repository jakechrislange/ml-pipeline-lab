"""Iris species classification: the smallest complete ML pipeline.

Run ``pipelab show iris`` for its structure or ``pipelab graph iris`` for a diagram.

Design notes:

* Data is validated before anything else, so bad input fails loudly at the start
  instead of producing a quietly wrong model at the end.
* Repeated rows are dropped before splitting. Iris contains one, and a random split can
  put a copy on each side, so the model would be tested on a row it was trained on.
* The scaler is fit on the training split only. Fitting it on all rows would leak
  test-set statistics into training, which is one of the most common pipeline bugs.
* A trivial baseline is trained alongside the real model. A metric means little until
  you know what "predict the most common class" scores.
* Training and evaluation of each model are separate tasks, so the graph shows which
  steps are independent and could run in parallel.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from pipelab import Pipeline

pipeline = Pipeline("iris", description="Classify iris species from flower measurements.")

TARGET = "target"
N_FEATURES = 4


class Classifier(Protocol):
    def predict(self, X: np.ndarray) -> np.ndarray: ...


@dataclass(frozen=True)
class Split:
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series


@dataclass(frozen=True)
class Features:
    X: np.ndarray
    y: np.ndarray


@pipeline.task
def raw_data() -> pd.DataFrame:
    """Load the iris dataset bundled with scikit-learn."""
    frame: pd.DataFrame = load_iris(as_frame=True).frame
    return frame


@pipeline.task
def validated_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    """Check the assumptions downstream tasks rely on."""
    if TARGET not in raw_data.columns:
        raise ValueError(f"expected a {TARGET!r} column")
    if raw_data.shape[1] - 1 != N_FEATURES:
        raise ValueError(f"expected {N_FEATURES} feature columns, got {raw_data.shape[1] - 1}")
    if raw_data.isna().to_numpy().any():
        raise ValueError("data contains missing values")
    return raw_data


@pipeline.task
def deduplicated_data(validated_data: pd.DataFrame) -> pd.DataFrame:
    """Drop repeated rows so no example can land in both training and test sets."""
    return validated_data.drop_duplicates(ignore_index=True)


@pipeline.task
def split(deduplicated_data: pd.DataFrame, test_size: float = 0.25, seed: int = 42) -> Split:
    """Hold out a stratified test set."""
    X = deduplicated_data.drop(columns=TARGET)
    y = deduplicated_data[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=seed, stratify=y
    )
    return Split(X_train=X_train, X_test=X_test, y_train=y_train, y_test=y_test)


@pipeline.task
def scaler(split: Split) -> StandardScaler:
    """Fit feature standardisation on the training split only."""
    return StandardScaler().fit(split.X_train)


@pipeline.task
def train_features(split: Split, scaler: StandardScaler) -> Features:
    """Scaled training features and labels."""
    return Features(X=scaler.transform(split.X_train), y=split.y_train.to_numpy())


@pipeline.task
def test_features(split: Split, scaler: StandardScaler) -> Features:
    """Scaled test features and labels."""
    return Features(X=scaler.transform(split.X_test), y=split.y_test.to_numpy())


@pipeline.task
def baseline_model(train_features: Features) -> DummyClassifier:
    """Always predict the most frequent class: the score to beat."""
    return DummyClassifier(strategy="most_frequent").fit(train_features.X, train_features.y)


@pipeline.task
def logreg_model(
    train_features: Features, regularization: float = 1.0, seed: int = 42
) -> LogisticRegression:
    """Logistic regression; higher ``regularization`` gives a simpler model."""
    model = LogisticRegression(alpha=regularization, max_iter=1_000, random_state=seed)
    return model.fit(train_features.X, train_features.y)


def _score(model: Classifier, features: Features) -> dict[str, float]:
    predictions = model.predict(features.X)
    return {
        "accuracy": float(accuracy_score(features.y, predictions)),
        "macro_f1": float(f1_score(features.y, predictions, average="macro")),
    }


@pipeline.task
def baseline_metrics(baseline_model: DummyClassifier, test_features: Features) -> dict[str, float]:
    """Baseline scores on the held-out test set."""
    return _score(baseline_model, test_features)


@pipeline.task
def logreg_metrics(logreg_model: LogisticRegression, test_features: Features) -> dict[str, float]:
    """Logistic regression scores on the held-out test set."""
    return _score(logreg_model, test_features)


@pipeline.task
def report(baseline_metrics: dict[str, float], logreg_metrics: dict[str, float]) -> str:
    """A small text table comparing the models."""
    rows: dict[str, dict[str, Any]] = {"baseline": baseline_metrics, "logreg": logreg_metrics}
    metrics = list(baseline_metrics)
    header = f"{'model':<10}" + "".join(f"{m:>10}" for m in metrics)
    body = [
        f"{name:<10}" + "".join(f"{scores[m]:>10.3f}" for m in metrics)
        for name, scores in rows.items()
    ]
    return "\n".join([header, *body])
