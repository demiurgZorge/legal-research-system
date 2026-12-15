"""Граф исследования. Узлы возвращают изменения состояния одного запроса."""

from langgraph.graph import END, START, StateGraph

from .nodes.assistant import Assistant
from .nodes.blank import create_blank
from .nodes.conclusion import Conclusion
from .nodes.overview import InitialReading, Overview
from .nodes.prepare import Prepare
from .nodes.retrieve import Retrieve
from .nodes.tools import Tools
from .specialists.service import Specialists
from .state import ResearchState
from .trace import traced


def route_request(state):
    if state.get("special"):
        return "special"
    return "blank" if state.get("blank_filename") else "prepare"


def after_assistant(state):
    return "tools" if state["pending"] else "conclusion"


def after_tools(state):
    return "conclusion" if state["stop"] else "assistant"


def build_graph(store, ai, corpus, limit):
    graph = StateGraph(ResearchState)
    nodes = {
        "special": Specialists(store, corpus),
        "blank": create_blank,
        "prepare": Prepare(ai),
        "retrieve": Retrieve(store, ai, corpus),
        "overview": Overview(ai),
        "read": InitialReading(store, corpus),
        "assistant": Assistant(ai, corpus),
        "tools": Tools(store, ai, corpus, limit),
        "conclusion": Conclusion(ai),
    }
    for name, node in nodes.items():
        graph.add_node(name, traced(name, node))
    graph.add_conditional_edges(START, route_request, ["blank", "prepare", "special"])
    graph.add_edge("special", END)
    graph.add_edge("blank", END)
    path = ["prepare", "retrieve", "overview", "read", "assistant"]
    for source, target in zip(path, path[1:]):
        graph.add_edge(source, target)
    graph.add_conditional_edges("assistant", after_assistant, ["tools", "conclusion"])
    graph.add_conditional_edges("tools", after_tools, ["assistant", "conclusion"])
    graph.add_edge("conclusion", END)
    return graph.compile()
