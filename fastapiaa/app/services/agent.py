import json
import os
from collections.abc import AsyncGenerator
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import select, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession

# 加载项目根目录 .env（含 DASHSCOPE_API_KEY / BASE_URL）
load_dotenv(Path(__file__).resolve().parents[3] / ".env")
# 再加载 fastapiaa/.env（DB 配置）
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from langchain_openai import ChatOpenAI  # noqa: E402

from app.config.db import AsyncSessionLocal  # noqa: E402
from app.models.chat import ChatMessage, Favorite  # noqa: E402

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
DASHSCOPE_BASE_URL = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/")
OPENAI_BASE_URL = DASHSCOPE_BASE_URL.rstrip("/") + "/v1"

SYSTEM_PROMPT = (
    "你是一位专业的拍照识题解题助手。用户会发来一道题目（可能带图片描述），"
    "请先识别题目内容，再给出清晰的解题步骤、关键公式和最终答案，语言通俗易懂。"
)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk_text(text: str, size: int = 8) -> list[str]:
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


def _build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model="qwen-plus",
        api_key=DASHSCOPE_API_KEY,
        base_url=OPENAI_BASE_URL,
        temperature=0.7,
        streaming=True,
        timeout=60,
    )


# ===== 自定义工具实现 =====

async def tool_list_favorites(db: AsyncSession) -> list[dict]:
    result = await db.execute(select(Favorite).order_by(Favorite.id.desc()))
    return [{"id": f.id, "title": f.title, "content": f.content} for f in result.scalars().all()]


async def tool_add_favorite(db: AsyncSession, title: str, content: str) -> str:
    fav = Favorite(thread_id="", title=title[:256], content=content)
    db.add(fav)
    await db.commit()
    return f"已收藏《{title}》"


def _detect_intent(message: str) -> str | None:
    text = message.strip()
    if ("收藏" in text and ("查看" in text or "列表" in text or "有哪些" in text)) or "收藏列表" in text:
        return "list"
    if "收藏" in text and ("加入" in text or "保存" in text or "收藏它" in text or "把刚才" in text):
        return "add"
    return None


def _extract_last_qa(history: list[dict]) -> tuple[str, str]:
    real_users = [m for m in history if m["role"] == "user" and "收藏" not in m["content"]]
    assistants = [
        m for m in history
        if m["role"] == "assistant"
        and "收藏" not in m["content"]
        and "你的收藏列表" not in m["content"]
    ]
    title = real_users[-1]["content"][:60] if real_users else "未命名题目"
    content = assistants[-1]["content"] if assistants else (real_users[-1]["content"] if real_users else "")
    return title, content


# ===== 对外接口 =====

async def get_messages(thread_id: str, db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.thread_id == thread_id)
        .order_by(ChatMessage.id.asc())
    )
    return [
        {"role": m.role, "content": m.content, "imageUrl": m.image_url}
        for m in result.scalars().all()
    ]


async def clear_messages(thread_id: str, db: AsyncSession) -> None:
    await db.execute(sa_delete(ChatMessage).where(ChatMessage.thread_id == thread_id))
    await db.commit()


async def stream_chat(message: str, image_url: str | None, thread_id: str) -> AsyncGenerator[str, None]:
    yield _sse("session", {"thread_id": thread_id})

    async with AsyncSessionLocal() as db:
        # 1) 载入历史 + 保存用户消息
        history = await get_messages(thread_id, db)
        user_row = ChatMessage(
            thread_id=thread_id, role="user", content=message, image_url=image_url
        )
        db.add(user_row)
        await db.commit()

        # 2) 判断是否触发收藏工具
        intent = _detect_intent(message)

        if intent == "list":
            yield _sse("status", {"stage": "favorite", "message": "正在查看收藏列表"})
            yield _sse("tool", {"name": "list_favorites", "label": "查看收藏列表", "status": "running"})
            favs = await tool_list_favorites(db)
            yield _sse("tool", {
                "name": "list_favorites", "label": "查看收藏列表",
                "status": "done", "result": favs,
            })
            if not favs:
                text = "你的收藏列表是空的，还没有收藏任何题目。"
            else:
                lines = [f"你共有 {len(favs)} 条收藏："]
                for f in favs:
                    lines.append(f"- **{f['title']}**\n  {f['content'][:100]}")
                text = "\n".join(lines)
            for chunk in _chunk_text(text):
                yield _sse("token", {"content": chunk})
            await _save_assistant(db, thread_id, text)
            yield _sse("done", {})
            return

        if intent == "add":
            yield _sse("status", {"stage": "favorite", "message": "正在加入收藏"})
            yield _sse("tool", {"name": "add_favorite", "label": "加入收藏", "status": "running"})
            title, content = _extract_last_qa(history)
            result = await tool_add_favorite(db, title, content)
            yield _sse("tool", {
                "name": "add_favorite", "label": "加入收藏",
                "status": "done", "result": result,
            })
            for chunk in _chunk_text(result):
                yield _sse("token", {"content": chunk})
            await _save_assistant(db, thread_id, result)
            yield _sse("done", {})
            return

        # 3) 普通解题：调用 Qwen 流式
        yield _sse("status", {"stage": "solving", "message": "正在思考解题思路"})
        try:
            llm = _build_llm()
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            for m in history[-10:]:
                messages.append({"role": m["role"], "content": m["content"]})
            user_content = message + (f"\n[参考图片地址：{image_url}]" if image_url else "")
            messages.append({"role": "user", "content": user_content})

            full = ""
            async for chunk in llm.astream(messages):
                piece = chunk.content or ""
                if piece:
                    full += piece
                    yield _sse("token", {"content": piece})

            if not full.strip():
                yield _sse("error", {"detail": "模型未返回有效内容"})
            else:
                await _save_assistant(db, thread_id, full)
                yield _sse("done", {})
        except Exception as e:
            yield _sse("error", {"detail": f"调用大模型失败：{type(e).__name__}: {e}"})


async def _reload_history(db: AsyncSession, thread_id: str) -> list[ChatMessage]:
    result = await db.execute(
        select(ChatMessage).where(ChatMessage.thread_id == thread_id).order_by(ChatMessage.id.asc())
    )
    return list(result.scalars().all())


async def _save_assistant(db: AsyncSession, thread_id: str, content: str) -> None:
    db.add(ChatMessage(thread_id=thread_id, role="assistant", content=content, image_url=None))
    await db.commit()