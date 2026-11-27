from fastapi import FastAPI
from app.core import settings
from app.routes import health_router,documents_router,chat_router

app = FastAPI(
    title = settings.APP_NAME
)

app.include_router(health_router)
app.include_router(documents_router)
app.include_router(chat_router)




