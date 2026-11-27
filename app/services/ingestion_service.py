from app.rag.chunking import split_documents
from app.rag.loader import load_document
from app.rag.vector_store import add_documents


def ingest_document(file_path: str) -> int:
    documents = load_document(file_path)
    chunks = split_documents(documents)

    if not chunks:
        return 0

    add_documents(chunks)
    return len(chunks)
