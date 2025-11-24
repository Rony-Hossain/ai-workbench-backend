# workbench/backend/src/core/graph.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

from core.agents import (
    run_planner_step,
    run_code_search_step,
    run_editor_step,
    run_tester_step,
)
from core.conversations import Conversation
from core.state import get_state


NodeKind = Literal["planner", "code_search", "editor", "tester"]


@dataclass
class GraphNode:
    id: str
    kind: NodeKind
    next_nodes: List[str] = field(default_factory=list)


@dataclass
class AgentGraph:
    workspace_id: str
    nodes: Dict[str, GraphNode]
    entry_node_id: str


@dataclass
class ExecutionContext:
    workspace_id: str
    user_input: str
    conversation: Conversation | None
    plan: str | None = None
    code_context: List[dict] = field(default_factory=list)
    edits: List[dict] = field(default_factory=list)
    test_results: List[dict] = field(default_factory=list)
    final_answer: str | None = None
    # internal flags
    abort: bool = False
    debug_log: List[str] = field(default_factory=list)


def create_default_graph(workspace_id: str) -> AgentGraph:
    """
    V1 multi-node graph:
      planner -> code_search -> editor -> tester
    """
    planner = GraphNode(id="planner", kind="planner", next_nodes=["code_search"])
    code_search = GraphNode(id="code_search", kind="code_search", next_nodes=["editor"])
    editor = GraphNode(id="editor", kind="editor", next_nodes=["tester"])
    tester = GraphNode(id="tester", kind="tester", next_nodes=[])

    nodes = {
        planner.id: planner,
        code_search.id: code_search,
        editor.id: editor,
        tester.id: tester,
    }

    return AgentGraph(
        workspace_id=workspace_id,
        nodes=nodes,
        entry_node_id=planner.id,
    )


async def run_graph(
    graph: AgentGraph,
    user_input: str,
    conv: Optional[Conversation] = None,
) -> ExecutionContext:
    """
    Walk nodes in a simple forward path starting from entry_node_id.
    Later you can support conditional branching based on planner's output.
    """
    state = get_state()
    if not state.workspace_registry.get(graph.workspace_id):
        raise ValueError(f"Workspace not registered: {graph.workspace_id}")

    ctx = ExecutionContext(
        workspace_id=graph.workspace_id,
        user_input=user_input,
        conversation=conv,
    )

    current_id = graph.entry_node_id
    visited: set[str] = set()

    while current_id:
        if current_id in visited:
            ctx.debug_log.append(f"Cycle detected at node {current_id}, breaking.")
            break
        visited.add(current_id)

        node = graph.nodes[current_id]
        ctx.debug_log.append(f"Running node: {node.id} ({node.kind})")

        if node.kind == "planner":
            ctx = await run_planner_step(ctx)
        elif node.kind == "code_search":
            ctx = await run_code_search_step(ctx)
        elif node.kind == "editor":
            ctx = await run_editor_step(ctx)
        elif node.kind == "tester":
            ctx = await run_tester_step(ctx)
        else:
            ctx.debug_log.append(f"Unknown node kind: {node.kind}")

        if ctx.abort:
            ctx.debug_log.append(f"Execution aborted at node {node.id}.")
            break

        # For now: linear flow, just use first next node if any.
        current_id = node.next_nodes[0] if node.next_nodes else None

    return ctx
