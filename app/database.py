import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
import asyncio
from dotenv import load_dotenv

load_dotenv()

_raw_url = os.getenv("DATABASE_URL", "")
DATABASE_URL = (
    _raw_url
    .replace("postgres://", "postgresql+asyncpg://")
    .replace("postgresql://", "postgresql+asyncpg://")
)

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=1800,
    pool_pre_ping=True,
    connect_args={
        "prepared_statement_cache_size": 0,
        "statement_cache_size": 0,
    },
)

AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def execute_with_retry(func, retries=3, delay=1):
    for attempt in range(retries):
        try:
            return await func()
        except Exception as e:
            if attempt == retries - 1:
                raise
            print(f"DB error (attempt {attempt + 1}/{retries}): {e}. Retrying...")
            await asyncio.sleep(delay)


async def get_or_create_session(user_id: str) -> str:
    async def _run():
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                text("""
                    SELECT id FROM chat_sessions
                    WHERE user_id = :user_id
                    ORDER BY last_active DESC
                    LIMIT 1
                """),
                {"user_id": user_id}
            )
            row = result.fetchone()

            if row:
                session_id = str(row[0])
                await db.execute(
                    text("UPDATE chat_sessions SET last_active = NOW() WHERE id = :id"),
                    {"id": session_id}
                )
                await db.commit()
                return session_id

            result = await db.execute(
                text("""
                    INSERT INTO chat_sessions (user_id)
                    VALUES (:user_id)
                    RETURNING id
                """),
                {"user_id": user_id}
            )
            session_id = str(result.fetchone()[0])
            await db.commit()
            return session_id

    return await execute_with_retry(_run)


async def save_message(user_id: str, session_id: str, role: str, content: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            await db.execute(
                text("""
                    INSERT INTO chat_messages (session_id, user_id, role, content)
                    VALUES (:session_id, :user_id, :role, :content)
                """),
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "role": role,
                    "content": content,
                }
            )
            await db.commit()

    return await execute_with_retry(_run)


async def load_history(user_id: str, limit: int = 20) -> list[dict]:
    async def _run():
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                text("""
                    SELECT role, content FROM chat_messages
                    WHERE user_id = :user_id
                    ORDER BY created_at DESC
                    LIMIT :limit
                """),
                {"user_id": user_id, "limit": limit}
            )
            rows = result.fetchall()
            return [{"role": r[0], "content": r[1]} for r in reversed(rows)]

    return await execute_with_retry(_run)


async def save_feedback(
    user_id: str,
    session_id: str,
    thumbs_up: bool | None = None,
    star_rating: int | None = None,
    free_text: str | None = None,
):
    async def _run():
        async with AsyncSessionLocal() as db:
            await db.execute(
                text("""
                    INSERT INTO feedback (session_id, user_id, thumbs_up, star_rating, free_text)
                    VALUES (:session_id, :user_id, :thumbs_up, :star_rating, :free_text)
                """),
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "thumbs_up": thumbs_up,
                    "star_rating": star_rating,
                    "free_text": free_text,
                }
            )
            await db.commit()

    return await execute_with_retry(_run)


async def get_session_id_for_user(user_id: str) -> str | None:
    async def _run():
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                text("""
                    SELECT id FROM chat_sessions
                    WHERE user_id = :user_id
                    ORDER BY last_active DESC
                    LIMIT 1
                """),
                {"user_id": user_id}
            )
            row = result.fetchone()
            return str(row[0]) if row else None

    return await execute_with_retry(_run)

async def save_unanswered_question(user_id: str, question: str, reply: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            await db.execute(
                text("""
                    INSERT INTO unanswered_questions (user_id, question, bot_reply)
                    VALUES (:user_id, :question, :reply)
                """),
                {"user_id": user_id, "question": question, "reply": reply}
            )
            await db.commit()
    return await execute_with_retry(_run)