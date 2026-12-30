"""Small, exact vector index scoped to one browser plus the shared demo."""

import hashlib
import re
import sqlite3
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from docx import Document
from pypdf import PdfReader

from .model import REVISION


def extract(name, raw):
    stream = BytesIO(raw)
    match Path(name).suffix.lower():
        case ".pdf":
            pdf = PdfReader(stream)
            if pdf.is_encrypted or len(pdf.pages) > 30:
                raise ValueError
            for number, page in enumerate(pdf.pages, 1):
                yield f"Page {number}", page.extract_text()
        case ".docx":
            with ZipFile(stream) as archive:
                if (
                    len(archive.infolist()) > 300
                    or sum(i.file_size for i in archive.infolist()) > 8_000_000
                ):
                    raise ValueError
            doc = Document(stream)
            lines = [p.text for p in doc.paragraphs]
            lines.extend(
                " ".join(c.text for c in row.cells)
                for t in doc.tables
                for row in t.rows
            )
            yield "Document", "\n\n".join(lines)
        case ".txt":
            yield "Text", raw.decode("utf-8-sig")
        case _:
            raise ValueError


def split(name, raw):
    result = []
    for label, text in extract(name, raw):
        if len(text) > 60_000 or "\0" in text:
            raise ValueError
        for paragraph in re.split(r"\n\s*\n", text):
            words = paragraph.split()
            for start in range(0, len(words), 110):
                excerpt = " ".join(words[start : start + 125])
                if label == "Text" and start == 0 and "\n" in paragraph.strip():
                    heading = paragraph.strip().splitlines()[0].strip()
                    if len(heading) < 90 and excerpt.startswith(heading + " "):
                        excerpt = heading + "\n" + excerpt[len(heading) + 1 :]
                if len(excerpt) > 1800 or len(result) >= 48:
                    raise ValueError
                result.append((f"{label} · §{len(result) + 1}", excerpt))
                if start + 125 >= len(words):
                    break
    if not result:
        raise ValueError
    return result


class Library:
    def __init__(self, path, encoder):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.encoder = encoder
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS docs(
                owner TEXT, name TEXT, digest TEXT, PRIMARY KEY(owner,name));
            CREATE TABLE IF NOT EXISTS chunks(
                owner TEXT, name TEXT, locator TEXT, body TEXT, vector BLOB,
                FOREIGN KEY(owner,name) REFERENCES docs ON DELETE CASCADE);
            CREATE INDEX IF NOT EXISTS scope ON chunks(owner);
            CREATE TABLE IF NOT EXISTS turns(
                id TEXT PRIMARY KEY, owner TEXT, thread TEXT, question TEXT, result TEXT,
                created TEXT DEFAULT CURRENT_TIMESTAMP, ticket TEXT UNIQUE);
            CREATE INDEX IF NOT EXISTS history ON turns(owner);
            """)
        for file in sorted(Path("corpus").glob("*.txt")):
            self.add("demo", file.name, file.read_bytes())

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, owner, name, raw):
        digest = REVISION + "-int8:" + hashlib.sha256(raw).hexdigest()
        with self.db() as db:
            if db.execute(
                "SELECT 1 FROM docs WHERE owner=? AND name=? AND digest=?",
                (owner, name, digest),
            ).fetchone():
                return
        chunks = split(name, raw)
        rows = []
        for i in range(0, len(chunks), 8):
            batch = chunks[i : i + 8]
            embeddings = self.encoder.encode([body for _, body in batch])
            for (locator, body), vector in zip(batch, embeddings, strict=True):
                rows.append((owner, name, locator, body, vector.tobytes()))
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM docs WHERE owner=? AND name=?", (owner, name))
            if (
                db.execute(
                    "SELECT count(*) FROM docs WHERE owner=?", (owner,)
                ).fetchone()[0]
                >= 10
            ):
                raise ValueError
            db.execute("INSERT INTO docs VALUES(?,?,?)", (owner, name, digest))
            db.executemany("INSERT INTO chunks VALUES(?,?,?,?,?)", rows)

    def rank(self, owner, query):
        with self.db() as db:
            rows = db.execute(
                """SELECT * FROM chunks JOIN docs USING(owner,name) WHERE owner IN (?, 'demo') AND digest LIKE ?
              ORDER BY owner='demo', name, locator""",
                (owner, REVISION + "-int8:%"),
            ).fetchall()
        vector = self.encoder.encode([query])[0]
        hits = []
        for row in rows:
            score = float(vector @ np.frombuffer(row["vector"], dtype=np.float32))
            hits.append(
                dict(
                    name=row["name"],
                    location=row["locator"],
                    text=row["body"],
                    demo=row["owner"] == "demo",
                    score=round(score, 4),
                )
            )
        return sorted(hits, key=lambda x: -x["score"])[:3]
