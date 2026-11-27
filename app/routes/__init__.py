from .health_route import router as health_router
from .documents_route import router as documents_router
from .chat_route import router as chat_router

__all__ = [
    "health_router",
    "documents_router",
    "chat_router"
]