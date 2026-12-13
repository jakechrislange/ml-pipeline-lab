"""Each task gets its own copy of its inputs, so tasks cannot affect one another."""

from pipelab import Pipeline, TaskState


def test_a_task_cannot_change_what_its_siblings_receive() -> None:
    pipeline = Pipeline("siblings")

    @pipeline.task
    def source() -> list[int]:
        return [3, 1, 2]

    @pipeline.task
    def sorter(source: list[int]) -> list[int]:
        source.sort()
        return source

    @pipeline.task
    def reader(source: list[int]) -> list[int]:
        return source

    result = pipeline.run()
    assert result.output("sorter") == [1, 2, 3]
    assert result.output("reader") == [3, 1, 2]
    assert result.output("source") == [3, 1, 2]


def test_a_task_cannot_change_config() -> None:
    pipeline = Pipeline("config")

    @pipeline.task
    def greedy(columns: list[str]) -> int:
        columns.clear()
        return len(columns)

    @pipeline.task
    def reader(greedy: int, columns: list[str]) -> list[str]:
        return columns

    columns = ["a", "b"]
    result = pipeline.run({"columns": columns})
    assert result.output("reader") == ["a", "b"]
    assert result.config == {"columns": ["a", "b"]}
    assert columns == ["a", "b"]


def test_mutable_defaults_do_not_leak_between_runs() -> None:
    pipeline = Pipeline("defaults")

    @pipeline.task
    def append(items: list[int] = []) -> list[int]:  # noqa: B006 - the hazard under test
        items.append(1)
        return items

    assert pipeline.run().output("append") == [1]
    assert pipeline.run().output("append") == [1]


def test_aliased_inputs_stay_aliased_within_one_task() -> None:
    pipeline = Pipeline("aliases")
    shared = [1]

    @pipeline.task
    def left() -> list[int]:
        return shared

    @pipeline.task
    def right() -> list[int]:
        return shared

    @pipeline.task
    def same(left: list[int], right: list[int]) -> bool:
        return left is right

    assert pipeline.run().output("same") is True


def test_an_input_that_cannot_be_copied_fails_its_consumer_with_a_clear_error() -> None:
    pipeline = Pipeline("uncopyable")

    @pipeline.task
    def stream() -> object:
        return (n for n in range(3))

    @pipeline.task
    def consumer(stream: object) -> None: ...

    result = pipeline.run()
    assert result.tasks_in(TaskState.FAILED) == ["consumer"]
    error = result.task_runs["consumer"].error
    assert isinstance(error, TypeError)
    assert "'stream'" in str(error)
