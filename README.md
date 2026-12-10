# LLM Support Assistant (Day 5)

A small support chatbot built with FastAPI and OpenRouter. It answers questions from uploaded documents, looks up customers and orders with tool calls, refuses when it does not know, and drafts (never sends) summary emails.

## Features
- **Document Q&A:** upload a `.txt`, `.md` or `.pdf`; answers show their sources.
- **Tool calling:** `get_customer` (CRM) and `get_order_status` (orders) backed by SQLite.
- **Safe refusals:** if the answer is not in the documents or tools, the bot says so instead of guessing.
- **Email draft:** `POST /draft-email` returns `{subject, body}` validated by Pydantic, in a formal or friendly tone. It never sends anything.
- **Chat UI:** plain HTML + JS with a loading indicator and friendly errors.
- **CORS:** only the origins listed in `ALLOWED_ORIGINS` are allowed.

## Architecture

```mermaid
flowchart LR
  UI["Browser UI<br/>static/index.html"] -->|"fetch: /chat, /documents, /draft-email"| API["FastAPI<br/>main.py"]
  API -->|"messages + tool schemas"| LLM["OpenRouter LLM<br/>(gpt-4o-mini)"]
  API -->|"search chunks"| DOCS["Document store<br/>in-memory chunks + keyword search"]
  API -->|"run_tool"| TOOLS["CRM / order tools<br/>tools.py"]
  TOOLS --> DB[("SQLite crm.db<br/>customers, orders")]
  DOCS -. "production option" .-> VEC[("Vector store<br/>e.g. Chroma")]
  DB -. "production option" .-> PG[("PostgreSQL")]
```

Flow for one chat message: the UI sends the message to FastAPI, which finds matching document chunks, sends the conversation and the tool schemas to the LLM, runs any tool the LLM asks for, and returns the answer with its sources and the tools used.

## Project structure
```
main.py            FastAPI app and endpoints
tools.py           get_customer, get_order_status, tool schemas
db.py              SQLite helpers and seed data
prompts/           chat.txt, draft_email.txt
static/index.html  chat UI
sample_docs/       policy.txt (test document)
e2e_test.py        10-scenario end-to-end test
test_tools.py      unit tests for the tools (mocked)
```

## Setup (Windows, Python 3.12)
```powershell
git clone https://github.com/rithikkannaryoho/llm-day5-task.git
cd llm-day5-task
py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Then open `.env` and put in your own OpenRouter key.

## Environment variables
| Variable | Purpose | Example |
|---|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key (never commit it) | `sk-or-...` |
| `MODEL` | Model name on OpenRouter | `openai/gpt-4o-mini` |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins (no `*`) | `http://localhost:8000,http://127.0.0.1:8000` |

## Run
```powershell
uvicorn main:app --reload
```
Open http://127.0.0.1:8000. The SQLite database `crm.db` is created automatically on first start.

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Chat UI |
| POST | `/documents` | Upload a document (multipart `file`) |
| POST | `/chat` | `{session_id, message}` returns `{answer, sources, tools_used}` |
| POST | `/draft-email` | `{session_id, tone}` returns `{subject, body}` |
| POST | `/sessions/{id}/messages` | Add a message to a session (used by tests) |

## Example questions
Upload `sample_docs/policy.txt` first.
- **Documents:** "How many days do I have to return an item?", "How long does express delivery take?"
- **CRM tool:** "What is Rahul Sharma's email and plan?"
- **Order tool:** "What is the status of order 1001?"
- **Refusal:** "What is the CEO's favourite colour?"
- Then click **Draft email** to get a summary of the chat.

## Tests
```powershell
python -m unittest test_tools -v   # unit tests with mocked DB
python e2e_test.py after           # needs the server running; writes results_after.md
```

## Limitations
Documents and sessions are kept in memory (lost on restart). Retrieval is keyword-based. For production, replace the document store with a vector store and SQLite with PostgreSQL, and set `ALLOWED_ORIGINS` to your real domain.