# Meta Social Integration (Assignments 1–3)

Django + React app for Facebook Login, Page/WABA discovery, Messenger/WhatsApp messaging, **RAG knowledge base**, and a **full-duplex voice agent**.

## Stack

- **Backend:** Django + DRF + SimpleJWT + SQLite + Channels/Daphne
- **Frontend:** React + Vite (`http://localhost:5173`)
- **Meta Graph API:** `v25.0`
- **RAG (free local):** Ollama embeddings + chat, Chroma vector store (Pinecone optional)
- **Voice:** Browser WebSocket duplex agent (Twilio Media Streams stubs + OpenAI Realtime env-ready)

## Prerequisites

- Python 3.11+, Node.js 18+
- **[Ollama](https://ollama.com)** installed and running
- Meta app with Facebook Login OAuth redirect:
  - `http://localhost:5173/auth/facebook/callback`
- Facebook Page under the authorizing user
- For live webhooks: **ngrok** (HTTPS tunnel to Django)

### Pull Ollama models (required for Assignment 3)

```powershell
ollama pull nomic-embed-text
ollama pull llama3.2
```

## Setup

### Backend

```powershell
cd assignment1\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Set META_* and keep OLLAMA_* defaults
python manage.py migrate
python manage.py runserver 8000
# Daphne (in INSTALLED_APPS) serves HTTP + WebSockets for /ws/voice/
```

### Frontend

```powershell
cd assignment1\frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## GitHub Pages (frontend only)

Live UI: https://faizanadeem06.github.io/meta-social-integration/

GitHub Pages hosts the React frontend only. The Django API, webhooks, RAG, and voice WebSocket still need a local or hosted backend (`VITE_API_URL`).

## Environment

See [backend/.env.example](backend/.env.example). Important Assignment 3 keys:

```env
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_CHAT_MODEL=llama3.2
OLLAMA_EMBED_MODEL=nomic-embed-text
# Optional later:
PINECONE_API_KEY=
OPENAI_API_KEY=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
TWILIO_MEDIA_STREAM_URL=
HUMAN_TRANSFER_NUMBER=
```

When `PINECONE_API_KEY` is empty, embeddings are stored in local **Chroma** under `backend/chroma_data/`.

## API overview

### Auth & Facebook (Assignment 1)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/auth/signup/` | Create account + JWT |
| POST | `/api/auth/login/` | Login + JWT |
| GET | `/api/facebook/connect/` | OAuth URL |
| POST | `/api/facebook/callback/` | Code → tokens + discovery |
| GET | `/api/facebook/status/` | Connection / pages / WABA |
| POST | `/api/facebook/refresh/` | Re-fetch assets + re-subscribe pages |
| DELETE | `/api/facebook/disconnect/` | Revoke + clear |

### Messaging (Assignment 2)

| Method | Path | Purpose |
|--------|------|---------|
| GET/POST | `/webhook` | Meta webhook verify + events |
| GET | `/api/conversations/` | List conversations |
| GET | `/api/conversations/{id}/messages/` | Message history |
| POST | `/api/messages/send/` | Send Messenger or WhatsApp text |
| POST | `/api/pages/{page_id}/enable-messaging/` | `subscribed_apps` for Page |
| POST | `/api/waba/{waba_id}/enable-messaging/` | Subscribe WABA (needs phone) |

### Knowledge + Voice (Assignment 3)

| Method | Path | Purpose |
|--------|------|---------|
| GET/POST | `/api/knowledge/documents/` | List / upload documents |
| DELETE | `/api/knowledge/documents/{id}/` | Remove document + vectors |
| POST | `/api/knowledge/documents/{id}/reprocess/` | Re-run extract/embed |
| POST | `/api/knowledge/chat/` | Test RAG chatbot |
| GET | `/api/voice/twilio/status/` | Twilio / Realtime config status |
| POST/GET | `/api/voice/twilio/incoming/` | TwiML stub for phone calls |
| WS | `/ws/voice/?token=<JWT>` | Browser full-duplex voice agent |

Inbound Messenger/WhatsApp messages automatically get a RAG reply (same knowledge base).

## Assignment 3 — what was built

1. **Knowledge Base UI** (`/knowledge`): upload PDF/DOCX, status list, delete, test chat.
2. **RAG pipeline:** extract → chunk → Ollama embed → Chroma (or Pinecone) → Ollama answer with strict business-only prompts.
3. **Facebook & WhatsApp:** webhook inbound → RAG → Meta Send API → store outbound message.
4. **Voice agent** (`/voice`): WebSocket session, mic with barge-in, three tools:
   - `business_knowledge_search`
   - `end_call`
   - `transfer_call` (uses `HUMAN_TRANSFER_NUMBER` / Twilio when configured)

### Twilio & Realtime R&D

- Twilio trial accounts often cannot use bidirectional Media Streams or unrestricted transfers (region/trial limits, including Pakistan).
- This project includes TwiML + env wiring for Media Streams; for free local learning use the **browser voice page**.
- Set `OPENAI_API_KEY` later if you want to swap in OpenAI Realtime models; do not replace duplex with a one-shot STT→LLM→TTS batch UX — the browser agent keeps a live session with interrupt support.

## Manual steps YOU must do (Meta / ngrok)

These cannot be done from code alone:

1. **Run ngrok:** `ngrok http 8000` → copy HTTPS URL.
2. **Meta Developer App → Webhooks**
   - Callback URL: `https://YOUR-NGROK/webhook`
   - Verify Token: same as `META_WEBHOOK_VERIFY_TOKEN` (default `learning_verify_token_2024`)
   - **Page** fields: `messages`, `message_deliveries`, `message_reads`, `message_reactions`, `message_echoes`, `messaging_postbacks`
   - **WhatsApp Business Account** field: `messages`
3. Click **Verify and save** (Django must be running).
4. In Meta UI, subscribe your Page to the app webhook if prompted.
5. In the app: Social Media → **Enable** on the Page (or Messages → Enable Page messaging).
6. From a Facebook account that is Admin/Tester of the Meta app, DM the Page.
7. Open **Messages** tab → see inbound → AI RAG reply (and/or reply from the UI).
8. **WhatsApp live:** needs a WABA/phone on the Business Portfolio.
9. Free ngrok URLs change on restart — update Meta Callback URL each time.

## Automated tests

```powershell
cd assignment1\backend
.\venv\Scripts\Activate.ps1
python -m pytest tests
```

## E2E checklist

### Assignment 1

1. Signup/login → Social Media → Connect Facebook → pages + business portfolio stored.

### Assignment 2 (Messenger)

1. ngrok + Meta webhook verify OK.
2. Enable Page messaging.
3. Inbound DM appears under **Messages**.
4. Reply from app appears in Messenger.

### Assignment 3

1. Install Ollama + pull models.
2. Upload a business PDF on **Knowledge Base** → status `ready`.
3. Test chat answers from the document.
4. Messenger/WhatsApp inbound gets AI reply.
5. **Voice** → Connect → Start mic → ask a business question; say goodbye to end; ask for a human to transfer.

## Architecture

- Meta client: `backend/social/services/meta.py`
- Account sync: `backend/social/services/sync.py`
- Webhooks + conversations: `backend/messaging/`
- RAG: `backend/knowledge/`
- Voice WS + Twilio stubs: `backend/voice/`
- UI: Social Media, Messages, Knowledge Base, Voice
