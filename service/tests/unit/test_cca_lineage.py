import pytest

from cognitive_memory.evidence.lineage import LineageNode, LineageRef, independent_origins


def ref(i, bank="personal", revision="1"):
    return LineageRef(str(i), bank, revision)


def check(nodes, target, fresh=True, **budgets):
    return independent_origins(target, nodes.get, lambda: fresh,
                               **({"max_nodes": 40, "max_depth": 30, "max_edges": 80} | budgets))


def test_equal_independent_count_for_ten_summaries_and_diamond():
    root = LineageNode(ref(0), origin_group="source")
    nodes = {root.ref: root}
    for i in range(1, 11):
        nodes[ref(i)] = LineageNode(ref(i), (ref(i - 1), root.ref))
    assert check(nodes, ref(10)).groups == check(nodes, root.ref).groups == {"source"}


@pytest.mark.parametrize("reason", ["cycle", "hidden", "synthetic", "revision", "revoked", "edges", "depth"])
def test_lineage_failure_releases_no_partial_groups(reason):
    root, target, hidden = ref(0), ref(1), ref(2, "private")
    nodes = {root: LineageNode(root, origin_group="visible")}
    parents = (root,)
    args = {}
    if reason == "cycle":
        parents += (target,)
    if reason == "hidden":
        parents += (hidden,)
    if reason == "synthetic":
        nodes[root] = LineageNode(root, synthetic=True, origin_group="simulated")
    if reason == "revision":
        nodes[root] = LineageNode(ref(0, revision="2"), origin_group="visible")
    if reason == "edges":
        parents += (root,)
        args["max_edges"] = 1
    if reason == "depth":
        args["max_depth"] = 0
    nodes[target] = LineageNode(target, parents)
    result = check(nodes, target, fresh=reason != "revoked", **args)
    assert result.groups is None and result.reason
    assert "private" not in result.reason


def test_deep_dag_iterative_and_shared_subtree_depth_is_bounded():
    nodes = {ref(0): LineageNode(ref(0), origin_group="a")}
    for i in range(1, 1200):
        nodes[ref(i)] = LineageNode(ref(i), (ref(i - 1),))
    assert check(nodes, ref(1199), max_nodes=1200, max_depth=1199, max_edges=1200).groups == {"a"}
    nodes[ref(1200)] = LineageNode(ref(1200), (ref(1), ref(2)))
    assert check(nodes, ref(1200), max_depth=2).reason == "budget_exhausted"
