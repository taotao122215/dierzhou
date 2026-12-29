from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.db import get_database
from app.services import agent

router = APIRouter(prefix="/api/v1/chat", tags=["对话"])


class ChatRequest(BaseModel):
    message: str = ""
    image_url: str | None = None
    thread_id: str = ""


@router.get("/messages")
async def get_messages(thread_id: str = "", db: AsyncSession = Depends(get_database)):
    return await agent.get_messages(thread_id, db)


@router.delete("/messages")
async def clear_messages(thread_id: str = "", db: AsyncSession = Depends(get_database)):
    await agent.clear_messages(thread_id, db)
    return {"ok": True}


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    return StreamingResponse(
        agent.stream_chat(request.message, request.image_url, request.thread_id),
        media_type="text/event-stream",
    )