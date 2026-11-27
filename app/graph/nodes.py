from app.graph.state import GraphState
from app.llm.llm import get_llm
from app.rag.vector_store import get_vector_store

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions about documents. "
    "Answer using only the provided context. "
    "If the answer is not in the context, say that you could not find it "
    "in the provided documents. Do not invent or guess information."
)

HUMAN_PROMPT = (
    "Context:\n{context}\n\n"
    "Question: {question}\n\n"
    "Answer based only on the context above."
)


def retrieve_documents(state: GraphState) -> dict:
    documents = get_vector_store().similarity_search(state["question"], k=4)
    context = "\n\n".join(document.page_content for document in documents)
    return {"context": context}


def generate_answer(state: GraphState) -> dict:
    context = state["context"].strip()

    if not context:
        return {"answer": "I could not find any relevant information in the uploaded documents."}

    messages = [
        ("system", SYSTEM_PROMPT),
        ("human", HUMAN_PROMPT.format(context=context, question=state["question"])),
    ]

    response = get_llm().invoke(messages)
    return {"answer": response.content}
