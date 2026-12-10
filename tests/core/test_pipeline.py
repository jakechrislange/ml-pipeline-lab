import pytest

from pipelab import ConfigError, CycleError, Pipeline, PipelineError


def make_pipeline() -> Pipeline:
    pipeline = Pipeline("demo")

    @pipeline.task
    def numbers(count: int = 3) -> list[int]:
        return list(range(count))

    @pipeline.task
    def doubled(numbers: list[int]) -> list[int]:
        return [2 * n for n in numbers]

    @pipeline.task
    def total(numbers: list[int], doubled: list[int], offset: int = 0) -> int:
        return sum(numbers) + sum(doubled) + offset

    return pipeline


def test_edges_are_inferred_from_parameter_names() -> None:
    assert make_pipeline().build_dag().edges == [
        ("numbers", "doubled"),
        ("numbers", "total"),
        ("doubled", "total"),
    ]


def test_declaration_order_does_not_matter() -> None:
    pipeline = Pipeline("reversed")

    @pipeline.task
    def consumer(producer: int) -> int:
        return producer + 1

    @pipeline.task
    def producer() -> int:
        return 1

    assert pipeline.build_dag().topological_sort() == ["producer", "consumer"]
    assert pipeline.run().output("consumer") == 2


def test_non_task_parameters_become_config() -> None:
    params = make_pipeline().config_parameters()
    assert {name: (p.default, p.used_by) for name, p in params.items()} == {
        "count": (3, ("numbers",)),
        "offset": (0, ("total",)),
    }


def test_run_uses_defaults_and_overrides() -> None:
    pipeline = make_pipeline()
    assert pipeline.run().output("total") == (0 + 1 + 2) + (0 + 2 + 4)
    assert pipeline.run({"count": 2, "offset": 10}).output("total") == 1 + 2 + 10


def test_unknown_config_key_is_rejected_before_running() -> None:
    with pytest.raises(ConfigError, match="cuont"):
        make_pipeline().run({"cuont": 5})


def test_missing_required_config_is_rejected_before_running() -> None:
    pipeline = Pipeline("needs_config")
    calls: list[str] = []

    @pipeline.task
    def first() -> int:
        calls.append("first")
        return 1

    @pipeline.task
    def second(first: int, threshold: float) -> bool:
        return first > threshold

    with pytest.raises(ConfigError, match="threshold"):
        pipeline.run()
    assert calls == []


def test_conflicting_defaults_for_a_shared_config_key_are_rejected() -> None:
    pipeline = Pipeline("conflict")

    @pipeline.task
    def a(seed: int = 1) -> int:
        return seed

    @pipeline.task
    def b(seed: int = 2) -> int:
        return seed

    with pytest.raises(PipelineError, match="seed"):
        pipeline.config_parameters()


def test_duplicate_task_names_are_rejected() -> None:
    pipeline = make_pipeline()
    with pytest.raises(PipelineError, match="already has a task"):

        @pipeline.task(name="numbers")
        def another() -> None: ...


def test_mutual_dependency_is_a_cycle() -> None:
    pipeline = Pipeline("loop")

    @pipeline.task
    def a(b: int) -> int:
        return b

    @pipeline.task
    def b(a: int) -> int:
        return a

    with pytest.raises(CycleError):
        pipeline.build_dag()


def test_decorator_returns_the_original_function() -> None:
    pipeline = Pipeline("direct")

    @pipeline.task
    def add_one(x: int = 0) -> int:
        return x + 1

    assert add_one(x=41) == 42
    assert pipeline.tasks["add_one"].description == ""


@pytest.mark.parametrize(
    "source",
    [
        "def f(*args): ...",
        "def f(**kwargs): ...",
        "def f(x, /): ...",
    ],
)
def test_inputs_must_be_named_parameters(source: str) -> None:
    namespace: dict[str, object] = {}
    exec(source, namespace)
    with pytest.raises(TypeError, match="not supported"):
        Pipeline("bad").task(namespace["f"])


def test_task_names_must_be_identifiers() -> None:
    with pytest.raises(ValueError, match="identifier"):
        Pipeline("bad").task(lambda: None)


def test_plan_for_targets_includes_only_what_they_need() -> None:
    assert make_pipeline().plan(["doubled"]).nodes == ["numbers", "doubled"]


def test_unknown_target_is_rejected() -> None:
    with pytest.raises(PipelineError, match="no task named"):
        make_pipeline().plan(["nope"])
