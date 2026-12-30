import hashlib
import json
import os
import re
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .graph import build
from .library import Library
from .model import Encoder

load_dotenv()
recent = deque()
lock = Lock()


@asynccontextmanager
async def lifespan(app):
    app.state.library = Library(os.getenv("DB_PATH", "data/resolve.db"), Encoder())
    app.state.graph = build(app.state.library)
    yield


app = FastAPI(title="ResolveAI", lifespan=lifespan)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        if (
            not request.headers.get("content-length", "").isdigit()
            or int(request.headers["content-length"]) > 2_000_000
        ):
            return JSONResponse({"detail": "Use a file under 2 MB."}, 413)
        with lock:
            now = time.monotonic()
            while recent and recent[0] < now - 60:
                recent.popleft()
            if len(recent) >= 60:
                return JSONResponse(
                    {"detail": "Demo busy. Try again in a minute."}, 429
                )
            recent.append(now)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def scope(x_workspace: str = Header(pattern=r"^[0-9a-f]{64}$")):
    return hashlib.sha256(x_workspace.encode()).hexdigest()


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    thread: UUID


class Confirmation(BaseModel):
    confirmed: Literal[True]


@app.get("/api/health")
def health():
    return {
        "ready": True,
        "tavily": bool(os.getenv("TAVILY_API_KEY")),
        "learn": True,
        "groq": bool(os.getenv("GROQ_API_KEY")),
    }


@app.get("/api/workspace")
def workspace(owner: str = Depends(scope)):
    with app.state.library.db() as db:
        docs = db.execute(
            """SELECT name,owner='demo' AS demo,count(*) AS chunks FROM chunks
            WHERE owner IN (?, 'demo') GROUP BY owner,name ORDER BY demo,name""",
            (owner,),
        ).fetchall()
        rows = db.execute(
            "SELECT * FROM turns WHERE owner=? ORDER BY rowid", (owner,)
        ).fetchall()
    return {
        "docs": [dict(d) for d in docs],
        "turns": [
            dict(
                id=r["id"],
                question=r["question"],
                thread=r["thread"],
                created=r["created"],
                ticket=r["ticket"],
                **json.loads(r["result"]),
            )
            for r in rows
        ],
    }


@app.post("/api/documents")
async def upload(request: Request, name: str, owner: str = Depends(scope)):
    if not re.fullmatch(r"[\w .()-]{1,95}\.(?:pdf|txt|docx)", name, re.I):
        raise HTTPException(400, "Use a simple PDF, DOCX or TXT filename.")
    raw = await request.body()
    try:
        await run_in_threadpool(app.state.library.add, owner, name, raw)
    except Exception:
        raise HTTPException(
            422, "Check the file format, readable text and demo limits."
        ) from None
    return {"saved": True}


@app.post("/api/ask")
def ask(payload: Question, owner: str = Depends(scope)):
    question = payload.question.strip()
    if not question:
        raise HTTPException(400, "Enter a question.")
    state = app.state.graph.invoke(
        {"owner": owner, "question": question}, {"recursion_limit": 12}
    )
    result = {key: state.get(key, []) for key in ("kind", "answer", "sources", "trace")}
    turn = str(uuid4())
    with app.state.library.db() as db:
        db.execute(
            "INSERT INTO turns(id,owner,thread,question,result) VALUES(?,?,?,?,?)",
            (turn, owner, str(payload.thread), question, json.dumps(result)),
        )
    return {"id": turn, **result}


@app.post("/api/turns/{turn}/ticket")
def confirm(turn: UUID, payload: Confirmation, owner: str = Depends(scope)):
    with app.state.library.db() as db:
        row = db.execute(
            """UPDATE turns SET ticket=coalesce(ticket,?)
            WHERE id=? AND owner=? RETURNING ticket""",
            ("IT-" + secrets.token_hex(5).upper(), str(turn), owner),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Request not found.")
        return {"ticket": row["ticket"]}


@app.delete("/api/workspace")
def clear(owner: str = Depends(scope)):
    with app.state.library.db() as db:
        db.execute("DELETE FROM docs WHERE owner=?", (owner,))
        db.execute("DELETE FROM turns WHERE owner=?", (owner,))
    return {"cleared": True}


if Path("web/dist").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
