from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config.db import lifespan
from app.models.user import User  # noqa: F401 确保模型注册到 metadata，建表时包含 user 表
from app.routers.auth import router as auth_router

app = FastAPI(title="FastAPI 登录注册示例", lifespan=lifespan)

app.include_router(auth_router)

app.mount("/", StaticFiles(directory="app/static", html=True), name="static")