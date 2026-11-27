import os

from dotenv import load_dotenv
from app.core import settings
from langchain_groq import ChatGroq

load_dotenv()


def get_llm() -> ChatGroq:
    api_key = settings.GROQ_API_KEY
    model = settings.GROQ_MODEL

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to your .env file.")

    if not model:
        raise ValueError("GROQ_MODEL is missing. Add it to your .env file.")

    return ChatGroq(
        api_key=api_key,
        model=model,
        temperature=0,
    )
