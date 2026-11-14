import os
import httpx

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
MAX_MESSAGE_LENGTH = 4096  # Telegram's hard limit per message


async def send_telegram_message(chat_id: int, text: str):
    """Send a reply, splitting into chunks if it exceeds Telegram's limit."""
    chunks = [
        text[i:i + MAX_MESSAGE_LENGTH]
        for i in range(0, len(text), MAX_MESSAGE_LENGTH)
    ]
    async with httpx.AsyncClient(timeout=30) as client:
        for chunk in chunks:
            await client.post(
                f"{TELEGRAM_API}/sendMessage",
                json={"chat_id": chat_id, "text": chunk},
            )


async def send_typing(chat_id: int):
    """Show the 'typing...' indicator while the bot thinks."""
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"{TELEGRAM_API}/sendChatAction",
            json={"chat_id": chat_id, "action": "typing"},
        )



async def send_feedback_prompt(chat_id: int):
    """Send thumbs and star buttons."""
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "👍 Helpful", "callback_data": "fb:up"},
                {"text": "👎 Not helpful", "callback_data": "fb:down"},
            ],
            [
                {"text": f"{n}⭐", "callback_data": f"fb:star:{n}"}
                for n in range(1, 6)
            ],
        ]
    }
    async with httpx.AsyncClient(timeout=15) as client:
        await client.post(
            f"{TELEGRAM_API}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": (
                    "How was your experience with BotEdu? 🙏\n\n"
                    "Tap a button below. To leave a written comment, send:\n"
                    "/feedback your message here"
                ),
                "reply_markup": keyboard,
            },
        )


async def answer_callback(callback_id: str, text: str):
    """Dismiss the button's loading spinner and show a small toast."""
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"{TELEGRAM_API}/answerCallbackQuery",
            json={"callback_query_id": callback_id, "text": text},
        )