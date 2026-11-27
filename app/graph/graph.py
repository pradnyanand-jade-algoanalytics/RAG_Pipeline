from langgraph.graph import END, START, StateGraph

from app.graph.nodes import generate_answer, retrieve_documents
from app.graph.state import GraphState


def get_graph():
    workflow = StateGraph(GraphState)

    workflow.add_node("retrieve_documents", retrieve_documents)
    workflow.add_node("generate_answer", generate_answer)

    workflow.add_edge(START, "retrieve_documents")
    workflow.add_edge("retrieve_documents", "generate_answer")
    workflow.add_edge("generate_answer", END)

    return workflow.compile()
