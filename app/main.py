import os
from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from app.telegram import (
    send_telegram_message, send_typing,
    send_feedback_prompt, answer_callback,
)
from app.database import (
    get_or_create_session, save_message, load_history,
    get_session_id_for_user, save_feedback, AsyncSessionLocal, text
)
from app.schemas import UserRequest, AssistantResponse, FeedbackResponse, FeedbackRequest
from app.extraction import extractor_chain
from app.rag import get_rag_context
from app.synthesis import generate_reply
from app.matching import (
    check_eligibility, suggest_courses,
    format_eligibility_block, format_suggestions_block, find_similar_courses, resolve_course
)
from app.database import save_unanswered_question
from app.synthesis import could_not_answer
from schools.lasu.undergraduate.lasu_aggregate import compute_screening_aggregate
from datetime import datetime
from zoneinfo import ZoneInfo

app = FastAPI(title="LASU Admission Screener API")

TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET")

CALC_KEYWORDS = [
    "calculate", "aggregate", "screening score",
    "what is my score", "compute", "my aggregate"
]


LAGOS_TZ = ZoneInfo("Africa/Lagos")

def get_time_greeting() -> str:
    hour = datetime.now(LAGOS_TZ).hour
    if 5 <= hour < 12:
        return "morning"
    elif 12 <= hour < 17:
        return "afternoon"
    else:
        return "evening"  # "Good night" is a farewell in English, so late hours still use "evening"


def get_current_date() -> str:
    return datetime.now(LAGOS_TZ).strftime("%A, %B %d, %Y")

async def _save_and_return(user_id: str, session_id: str, reply: str) -> AssistantResponse:
    """Helper to always save assistant reply before returning."""
    await save_message(user_id, session_id, "assistant", reply)
    return AssistantResponse(reply=reply)


@app.post("/api/chat", response_model=AssistantResponse)
async def process_screening_query(payload: UserRequest):
    raw_query = payload.message.strip()
    user_id = payload.user_id
    aggregate_block = ""
    matching_block = ""
    time_of_day = get_time_greeting()

    # Load history and session
    history = await load_history(user_id, limit=20)
    session_id = await get_or_create_session(user_id)
    await save_message(user_id, session_id, "user", raw_query)

    # --- EXTRACTION ---
    try:
        data_profile = extractor_chain.invoke({"user_message": raw_query})
    except Exception as err:
        err_str = str(err)
        if "RESOURCE_EXHAUSTED" in err_str or "429" in err_str:
            return await _save_and_return(
                user_id, session_id,
                "I'm having a little trouble thinking right now 🤔 — "
                "please try again in a few minutes!"
            )
        raise HTTPException(status_code=500, detail=f"Extraction layer failure: {err_str}")

    # List of keywords that indicate a general programme/policy question
    # not a specific course lookup — skip course existence check for these
    PROGRAMME_KEYWORDS = [
        "jupeb", "pre-degree", "pre degree", "predegree",
        "diploma", "part-time", "part time", "pt", "postgraduate",
        "pg", "masters", "phd", "nce", "direct entry",
        "hostel", "accommodation", "fee", "school fee",
        "iive", "indigene", "screening", "news", "update",
        "admission", "form", "portal", "registration",
    ]

    def is_programme_question(text: str) -> bool:
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in PROGRAMME_KEYWORDS)

    # --- COURSE EXISTENCE CHECK ---
    # Course existence check — only for specific course lookups
    if data_profile.requested_course and not is_programme_question(raw_query):
        resolved = resolve_course(data_profile.requested_course)
        if resolved is None:
            similar = find_similar_courses(data_profile.requested_course)
            suggestion_text = f" You might be looking for: {', '.join(similar)}." if similar else ""
            return await _save_and_return(
                user_id, session_id,
                f"LASU does not offer {data_profile.requested_course}.{suggestion_text} "
                f"Feel free to ask me about any course you're interested in!"
            )
        # Overwrite with the official name so eligibility and aggregate
        # lookups downstream match exactly
        data_profile.requested_course = resolved

    user_wants_calculation = any(k in raw_query.lower() for k in CALC_KEYWORDS)

    # --- SCORING AND MATCHING ---
    if data_profile.jamb_score or data_profile.sittings:
        unified_olevels = {}
        for sitting in data_profile.sittings:
            for subject, grade in sitting.items():
                unified_olevels[subject] = grade.upper()

        second_sitting_subjects = (
            set(data_profile.sittings[1].keys())
            if len(data_profile.sittings) > 1 else set()
        )

        user_olevel_subjects = set(unified_olevels.keys())
        user_jamb_subjects = set(s.lower() for s in data_profile.jamb_subjects)

        # Aggregate calculation — only when explicitly requested
        if user_wants_calculation:
            if not data_profile.requested_course:
                return await _save_and_return(
                    user_id, session_id,
                    "Please specify the course you are applying for so I can "
                    "calculate your aggregate based on the correct subject combination."
                )

            calculations = compute_screening_aggregate(
                jamb_score=data_profile.jamb_score,
                olevel_results=unified_olevels,
                second_sitting_subjects=second_sitting_subjects,
                course_name=data_profile.requested_course,
            )

            if not calculations["eligible"]:
                return await _save_and_return(
                    user_id, session_id, calculations["reason"]
                )

            top_subjects_display = ", ".join(
                f"{s['subject'].upper()}({s['raw']}→{s['after_penalty']}pts)"
                if calculations["is_split_sitting"]
                else f"{s['subject'].upper()}({s['raw']}pts)"
                for s in calculations["top_subjects"]
            )

            aggregate_block = (
                f"--- AGGREGATE CALCULATION ({calculations['course']}) ---\n"
                f"Final Aggregate: {calculations['aggregate']}/100\n"
                f"JAMB Contribution: {calculations['jamb_contribution']}/60 "
                f"(Score: {data_profile.jamb_score})\n"
                f"O-Level Raw Total: {calculations['olevel_raw_total']}\n"
                + (f"Two-Sittings Penalty: -{calculations['penalty']} pts "
                   f"(10% per subject)\n"
                   if calculations["is_split_sitting"] else "")
                + (f"Scaling Applied: {calculations['scale_note']}\n"
                   if calculations.get("scale_note") else "")
                + f"O-Level Contribution: {calculations['olevel_contribution']}/40\n"
                f"Subjects Used: {top_subjects_display}\n"
                f"------------------------------------------------------\n"
            )

        # Course suggestion or eligibility check
        if user_olevel_subjects and user_jamb_subjects:
            if data_profile.requested_course:
                eligibility = check_eligibility(
                    data_profile.requested_course,
                    user_olevel_subjects,
                    user_jamb_subjects,
                )
                matching_block = (
                    "--- COURSE ELIGIBILITY CHECK ---\n"
                    + format_eligibility_block(eligibility)
                    + "\n--------------------------------\n"
                )
            else:
                suggestions = suggest_courses(user_olevel_subjects, user_jamb_subjects)
                matching_block = (
                    "--- ELIGIBLE COURSES ---\n"
                    + format_suggestions_block(suggestions)
                    + "\n------------------------\n"
                )

    # --- RAG CONTEXT ---
    retrieved_rag_text = get_rag_context(raw_query)

    # --- SYNTHESIS ---
    try:
        reply_text = generate_reply(
            raw_query=raw_query,
            retrieved_rag_text=retrieved_rag_text,
            aggregate_block=aggregate_block + "\n" + matching_block,
            time_of_day=time_of_day,
            current_date=get_current_date(),
            history=history,
        )
        if could_not_answer(reply_text):
            await save_unanswered_question(user_id, raw_query, reply_text)

    except Exception as err:
        err_str = str(err)
        if "RESOURCE_EXHAUSTED" in err_str or "429" in err_str:
            return await _save_and_return(
                user_id, session_id,
                "I'm having a little trouble thinking right now 🤔 — "
                "please try again in a few minutes!"
            )
        raise HTTPException(status_code=500, detail=f"Synthesis failure: {err_str}")

    return await _save_and_return(user_id, session_id, reply_text)


# --- FEEDBACK ---
@app.post("/api/feedback", response_model=FeedbackResponse)
async def submit_feedback(payload: FeedbackRequest):
    if payload.thumbs_up is None and payload.star_rating is None and payload.free_text is None:
        raise HTTPException(
            status_code=400,
            detail="At least one of thumbs_up, star_rating, or free_text must be provided."
        )
    if payload.star_rating is not None and not (1 <= payload.star_rating <= 5):
        raise HTTPException(
            status_code=400,
            detail="star_rating must be between 1 and 5."
        )

    session_id = await get_session_id_for_user(payload.user_id)
    if not session_id:
        raise HTTPException(status_code=404, detail="No session found for this user.")

    await save_feedback(
        user_id=payload.user_id,
        session_id=session_id,
        thumbs_up=payload.thumbs_up,
        star_rating=payload.star_rating,
        free_text=payload.free_text,
    )
    return FeedbackResponse(message="Thank you for your feedback!")


# --- ADMIN ---
@app.get("/admin/stats")
async def get_stats():
    async with AsyncSessionLocal() as db:
        users = await db.execute(text("SELECT COUNT(DISTINCT user_id) FROM chat_sessions"))
        messages = await db.execute(text("SELECT COUNT(*) FROM chat_messages"))
        feedback_count = await db.execute(text("SELECT COUNT(*) FROM feedback"))
        avg_rating = await db.execute(
            text("SELECT ROUND(AVG(star_rating), 1) FROM feedback WHERE star_rating IS NOT NULL")
        )
        active_today = await db.execute(
            text("SELECT COUNT(DISTINCT user_id) FROM chat_sessions WHERE last_active >= CURRENT_DATE")
        )
        return {
            "total_users": users.scalar(),
            "total_messages": messages.scalar(),
            "total_feedback": feedback_count.scalar(),
            "average_rating": avg_rating.scalar(),
            "active_today": active_today.scalar(),
        }

@app.get("/admin/unanswered")
async def get_unanswered_questions():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                SELECT question, COUNT(*) as asked_count,
                MAX(created_at) as last_asked
                FROM unanswered_questions
                GROUP BY question
                ORDER BY asked_count DESC
            """)
        )
        rows = result.fetchall()
        return [
            {
                "question": r[0],
                "asked_count": r[1],
                "last_asked": r[2]
            }
            for r in rows
        ]



WELCOME_MESSAGE = (
    "Hi! 👋 I'm phaam, your LASU admissions assistant.\n\n"
    "I can help you with:\n"
    "• Course requirements (O'Level & JAMB subjects)\n"
    "• Courses you qualify for based on your results\n"
    "• Aggregate score calculation\n"
    "• Admission rules, IIVE, hostel fees and more\n\n"
    "Just type your question!"
)


async def handle_telegram_message(chat_id: int, text: str):
    """Run the normal chat pipeline and send the reply back to Telegram."""
    try:
        await send_typing(chat_id)
        payload = UserRequest(message=text, user_id=f"tg_{chat_id}")
        response = await process_screening_query(payload)
        await send_telegram_message(chat_id, response.reply)
    except Exception as err:
        print(f"Telegram handler error: {err}")
        await send_telegram_message(
            chat_id,
            "I'm having a little trouble thinking right now 🤔 — please try again in a moment!",
        )

async def handle_feedback_callback(callback: dict):
    data = callback.get("data", "")
    if not data.startswith("fb:"):
        return

    chat_id = callback["message"]["chat"]["id"]
    user_id = f"tg_{chat_id}"
    parts = data.split(":")

    thumbs_up, star_rating = None, None
    if parts[1] == "up":
        thumbs_up = True
    elif parts[1] == "down":
        thumbs_up = False
    elif parts[1] == "star":
        star_rating = int(parts[2])

    session_id = await get_session_id_for_user(user_id)
    if session_id:
        await save_feedback(
            user_id=user_id,
            session_id=session_id,
            thumbs_up=thumbs_up,
            star_rating=star_rating,
        )
    await answer_callback(callback["id"], "Thanks for your feedback! 🙏")

@app.post("/telegram/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    # Reject anything that isn't genuinely from Telegram
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")

    update = await request.json()

    # Button taps arrive as "callback_query", not "message"
    callback = update.get("callback_query")
    if callback:
        background_tasks.add_task(handle_feedback_callback, callback)
        return {"status": "ok"}

    message = update.get("message")
    if not message:
        return {"status": "ignored"}

    chat_id = message["chat"]["id"]
    text = message.get("text")

    if not text:
        await send_telegram_message(
            chat_id, "I can only read text messages for now. Please type your question 🙂"
        )
        return {"status": "ok"}

    if text.startswith("/start"):
        await send_telegram_message(chat_id, WELCOME_MESSAGE)
        return {"status": "ok"}

    if text.startswith("/feedback"):
        comment = text[len("/feedback"):].strip()
        if comment:
            user_id = f"tg_{chat_id}"
            session_id = await get_session_id_for_user(user_id)
            if session_id:
                await save_feedback(user_id=user_id, session_id=session_id, free_text=comment)
            await send_telegram_message(chat_id, "Thank you, your comment has been recorded! 🙏")
        else:
            await send_feedback_prompt(chat_id)
        return {"status": "ok"}

    background_tasks.add_task(handle_telegram_message, chat_id, text)
    return {"status": "ok"}