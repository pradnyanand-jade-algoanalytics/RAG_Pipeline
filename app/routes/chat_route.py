from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.graph.graph import get_graph

router = APIRouter(prefix="/chat",tags=["Chat"])


class QuestionRequest(BaseModel):
    question: str


@router.post("/ask")
def ask_question(request: QuestionRequest) -> dict:
    graph = get_graph()

    try:
        result = graph.invoke(
            {
                "question": request.question,
                "context": "",
                "answer": "",
            }
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate an answer: {exc}",
        ) from exc

    return {"answer": result["answer"]}
