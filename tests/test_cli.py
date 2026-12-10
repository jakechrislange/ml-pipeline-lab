import pytest

from pipelab.cli import EXIT_OK, EXIT_USAGE, main

pytest.importorskip("sklearn")


def test_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list"]) == EXIT_OK
    assert "iris" in capsys.readouterr().out.split()


def test_show_lists_layers_and_config(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show", "iris"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "Layers" in out
    assert "regularization = 1.0" in out


def test_graph_prints_mermaid(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["graph", "iris"]) == EXIT_OK
    assert capsys.readouterr().out.startswith("flowchart TD")


def test_run_with_overrides_and_target(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["run", "iris", "--set", "regularization=0.5", "--target", "logreg_metrics"])
    assert code == EXIT_OK
    out = capsys.readouterr().out
    assert "[logreg_metrics]" in out
    assert "baseline_model" not in out


def test_unknown_config_key_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "iris", "--set", "learning_rate=0.1"]) == EXIT_USAGE
    assert "unknown config key" in capsys.readouterr().err


def test_unknown_pipeline_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show", "nope"]) == EXIT_USAGE
    assert "no pipeline named" in capsys.readouterr().err


def test_malformed_override_is_rejected() -> None:
    with pytest.raises(SystemExit):
        main(["run", "iris", "--set", "no_equals_sign"])
