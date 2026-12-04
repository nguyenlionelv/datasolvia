from langgraph.graph import END, START, StateGraph

from ai_service.agent.state import AgentState


def create_graph(nodes):
    graph = StateGraph(AgentState)
    graph.add_node("resolve", nodes.resolve)
    graph.add_node("plan", nodes.plan)
    graph.add_node("execute", nodes.execute)
    graph.add_node("validate", nodes.validate)
    graph.add_node("finalize", nodes.finalize)
    graph.add_edge(START, "resolve")
    graph.add_edge("resolve", "plan")
    graph.add_conditional_edges("plan", lambda state: state["route"],
                                {"tools": "execute", "answer": "finalize", "ask": END})
    graph.add_edge("execute", "validate")
    graph.add_edge("validate", "plan")
    graph.add_edge("finalize", END)
    return graph.compile()
