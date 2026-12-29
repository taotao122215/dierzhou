from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config.db import lifespan
from app.models.user import User  # noqa: F401 确保模型注册到 metadata，建表时包含 user 表
from app.models.chat import ChatMessage, Favorite  # noqa: F401 同上，注册 chat_message / favorite 表
from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.oss import router as oss_router

app = FastAPI(title="FastAPI 登录注册示例", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(oss_router)

app.mount("/", StaticFiles(directory="app/static", html=True), name="static")