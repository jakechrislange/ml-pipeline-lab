import pytest

from pipelab import DAG, CycleError


def diamond() -> DAG:
    """a -> b -> d and a -> c -> d."""
    dag = DAG()
    for upstream, downstream in [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")]:
        dag.add_edge(upstream, downstream)
    return dag


def test_topological_sort_puts_every_edge_forward() -> None:
    dag = diamond()
    position = {node: i for i, node in enumerate(dag.topological_sort())}
    assert all(position[u] < position[v] for u, v in dag.edges)


def test_topological_sort_breaks_ties_by_insertion_order() -> None:
    dag = DAG()
    for node in ["z", "y", "x"]:
        dag.add_node(node)
    assert dag.topological_sort() == ["z", "y", "x"]


def test_self_loop_is_rejected() -> None:
    with pytest.raises(CycleError):
        DAG().add_edge("a", "a")


def test_cycle_error_names_the_cycle_and_leaves_graph_unchanged() -> None:
    dag = DAG()
    dag.add_edge("a", "b")
    dag.add_edge("b", "c")
    with pytest.raises(CycleError) as info:
        dag.add_edge("c", "a")
    assert info.value.cycle == ["c", "a", "b", "c"]
    assert dag.edges == [("a", "b"), ("b", "c")]


def test_layers_group_nodes_that_could_run_in_parallel() -> None:
    assert diamond().layers() == [["a"], ["b", "c"], ["d"]]


def test_layers_follow_the_longest_path() -> None:
    dag = DAG()
    dag.add_edge("a", "b")
    dag.add_edge("b", "c")
    dag.add_edge("a", "c")  # shortcut must not pull c into layer 1
    assert dag.layers() == [["a"], ["b"], ["c"]]


def test_empty_graph() -> None:
    dag = DAG()
    assert dag.topological_sort() == []
    assert dag.layers() == []


def test_direct_and_transitive_neighbours() -> None:
    dag = diamond()
    assert dag.upstream("d") == ["b", "c"]
    assert dag.downstream("a") == ["b", "c"]
    assert dag.ancestors("d") == ["a", "b", "c"]
    assert dag.descendants("b") == ["d"]
    assert dag.roots() == ["a"]
    assert dag.leaves() == ["d"]


def test_subgraph_keeps_only_edges_between_kept_nodes() -> None:
    sub = diamond().subgraph(["a", "b", "d"])
    assert sub.nodes == ["a", "b", "d"]
    assert sub.edges == [("a", "b"), ("b", "d")]


def test_unknown_node_raises_key_error() -> None:
    with pytest.raises(KeyError, match="missing"):
        diamond().upstream("missing")


def test_mermaid_includes_every_node_and_edge() -> None:
    dag = diamond()
    dag.add_node("isolated")
    text = dag.to_mermaid()
    assert text.splitlines()[0] == "flowchart TD"
    assert '["isolated"]' in text
    assert text.count("-->") == len(dag.edges)
