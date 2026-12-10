import io
import json
import os
import re
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field, ValidationError
from pypdf import PdfReader

from db import init_db
from tools import TOOL_SCHEMAS, run_tool

load_dotenv()
init_db()
BASE = Path(__file__).parent
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.getenv("OPENROUTER_API_KEY"))
MODEL = os.getenv("MODEL", "openai/gpt-4o-mini")
DRAFT_PROMPT = (BASE / "prompts" / "draft_email.txt").read_text(encoding="utf-8")
CHAT_PROMPT = (BASE / "prompts" / "chat.txt").read_text(encoding="utf-8")

app = FastAPI(title="LLM Day 5 API")

# CORS: only the origins listed in .env (never "*"). In production set ALLOWED_ORIGINS to your real domain.
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

SESSIONS: dict[str, list[dict]] = {}
DOCS: list[dict] = []  # {"file": str, "text": str}
STOP = {"the", "and", "for", "what", "how", "are", "you", "with", "this", "that", "from", "have", "can", "does", "was", "were", "your"}


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class DraftRequest(BaseModel):
    session_id: str
    tone: Literal["formal", "friendly"] = "formal"


class EmailDraft(BaseModel):
    subject: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=20)


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    file: str
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    tools_used: list[str] = []


def clean(raw: str) -> str:
    return raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()


def call_llm(messages: list[dict], json_mode: bool = False) -> str:
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    try:
        r = client.chat.completions.create(model=MODEL, messages=messages, temperature=0.3, **extra)
    except OpenAIError as e:
        raise HTTPException(502, f"LLM error: {e}")
    return r.choices[0].message.content or ""


def words(t: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 2 and w not in STOP}


def retrieve(q: str, k: int = 3) -> list[dict]:
    qw = words(q)
    scored = sorted(((len(qw & words(c["text"])), c) for c in DOCS), key=lambda x: -x[0])
    return [c for s, c in scored[:k] if s > 0]


def chunk(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    return [text[i:i + size] for i in range(0, len(text), size - overlap)]


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/documents")
async def upload_document(file: UploadFile):
    data = await file.read()
    if len(data) > 5_000_000:
        raise HTTPException(413, "File too large (max 5 MB)")
    name = (file.filename or "").lower()
    if name.endswith(".pdf"):
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    elif name.endswith((".txt", ".md")):
        text = data.decode("utf-8", errors="ignore")
    else:
        raise HTTPException(400, "Unsupported file type. Please upload a .txt, .md or .pdf file.")
    chunks = chunk(text)
    if not chunks:
        raise HTTPException(400, "No readable text found in this file.")
    DOCS.extend({"file": file.filename, "text": c} for c in chunks)
    return {"filename": file.filename, "chunks": len(chunks)}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    hits = retrieve(req.message)
    context = "\n\n".join(f"[{h['file']}] {h['text']}" for h in hits) or "(no relevant documents found)"
    history = SESSIONS.setdefault(req.session_id, [])
    history.append({"role": "user", "content": req.message})
    messages = [{"role": "system", "content": CHAT_PROMPT.replace("{context}", context)}] + history[-6:]

    tools_used: list[str] = []
    for _ in range(4):  # tool-calling loop
        try:
            r = client.chat.completions.create(
                model=MODEL, messages=messages, tools=TOOL_SCHEMAS, temperature=0.3
            )
        except OpenAIError as e:
            raise HTTPException(502, f"LLM error: {e}")
        msg = r.choices[0].message
        if not msg.tool_calls:
            answer = msg.content or ""
            break
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })
        for tc in msg.tool_calls:
            tools_used.append(tc.function.name)
            result = run_tool(tc.function.name, tc.function.arguments)
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})
    else:
        answer = "Sorry, I couldn't complete that request. Please try again."

    history.append({"role": "assistant", "content": answer})
        
    return ChatResponse(
        answer=answer,
        sources=[] if tools_used else [Source(file=h["file"], snippet=h["text"][:150] + "…") for h in hits],
        tools_used=tools_used,
    )


@app.post("/sessions/{session_id}/messages")
def add_message(session_id: str, msg: Message):
    SESSIONS.setdefault(session_id, []).append(msg.model_dump())
    return {"session_id": session_id, "messages": len(SESSIONS[session_id])}


@app.post("/draft-email", response_model=EmailDraft)
def draft_email(req: DraftRequest):
    history = SESSIONS.get(req.session_id)
    if not history:
        raise HTTPException(404, "Session not found or empty")

    convo = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history)
    prompt = DRAFT_PROMPT.replace("{tone}", req.tone).replace("{conversation}", convo)

    for _ in range(3):  # retry on invalid JSON
        raw = clean(call_llm([{"role": "user", "content": prompt}], json_mode=True))
        try:
            return EmailDraft.model_validate_json(raw)  # draft only, never sent
        except ValidationError as e:
            prompt += f"\n\nYour last output was invalid: {e}. Return ONLY valid JSON."
    raise HTTPException(502, "Model failed to return a valid draft")