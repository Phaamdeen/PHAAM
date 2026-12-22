# EduBot — AI University Admissions Assistant

An intelligent admissions chatbot that helps prospective university students 
navigate the admission process through natural language conversation.

Currently supporting **Lagos State University (LASU)** with plans to expand 
to other Nigerian universities.

## Features

- 🎓 Course requirement lookup (O'Level & JAMB subjects)
- 🧮 Aggregate score calculator (60/40 JAMB/O'Level weighting)
- 📚 Course suggestion based on subject combination
- 💬 Persistent chat history across sessions
- ⭐ Session feedback collection
- 🕐 Time-aware conversational responses
- 🔒 Anti-hallucination guardrails

## Tech Stack

- **Backend:** FastAPI, Python
- **AI:** OpenAI GPT-4o-mini, LangChain
- **RAG:** ChromaDB (dev), Pinecone (production)
- **Embeddings:** OpenAI text-embedding-3-small
- **Database:** PostgreSQL (Supabase)
- **Deployment:** Render (coming soon)

## Currently Supported Institutions

| Institution | Status |
|---|---|
| Lagos State University (LASU) | ✅ Active |
| Other universities | 🔜 Coming soon |

## Test on Telegram
# https://t.me/phaam_bot

## Setup

```bash
# Clone the repo
git clone https://github.com/yourusername/lasu-rag-bot.git

# Install dependencies
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env
# Fill in your API keys in .env

# Ingest knowledge base
python ingest.py

# Run the server
uvicorn app.main:app --reload
```

## Environment Variables

See `.env.example` for all required variables.

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/chat` | POST | Send a message to the bot |
| `/api/feedback` | POST | Submit session feedback |
| `/admin/stats` | GET | View usage statistics |

## License

Private — all rights reserved.
