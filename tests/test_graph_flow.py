from workbench.backend.src.core.graph import LangGraph


def test_graph_add():
    g = LangGraph()
    g.add_node('n1', {'type':'start'})
    assert 'n1' in g.traverse()
