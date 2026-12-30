from io import BytesIO
from uuid import uuid4

import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas

from app import providers
from app.main import app

A = {"X-Workspace": "a" * 64}
B = {"X-Workspace": "b" * 64}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "db"))
    for key in ["GROQ_API_KEY", "TAVILY_API_KEY"]:
        monkeypatch.delenv(key, raising=False)
    with TestClient(app) as c:
        yield c


def ask(c, q, headers=A):
    response = c.post(
        "/api/ask", headers=headers, json={"thread": str(uuid4()), "question": q}
    )
    assert response.is_success, response.text
    return response.json()


def test_evidence_and_retry(client):
    assert ask(client, "Hello")["kind"] == "greeting"
    answer = ask(client, "PTO?")
    assert "22 days" in answer["answer"] == answer["sources"][0]["text"]
    assert sum("Rewrite" in step for step in answer["trace"]) == 1
    missing = ask(client, "What is the contract price of the VPN?")
    assert missing["kind"] == "abstain" and not missing["sources"]
    assert sum("Retrieved" in step for step in missing["trace"]) == 2


def test_ticket_is_explicit_scoped_and_idempotent(client):
    result = ask(client, "Open a support ticket")
    assert result["kind"] == "escalation"
    url = "/api/turns/" + result["id"] + "/ticket"
    assert client.post(url, headers=A, json={"confirmed": False}).status_code == 422
    assert client.get("/api/workspace", headers=A).json()["turns"][0]["ticket"] is None
    assert client.post(url, headers=B, json={"confirmed": True}).status_code == 404

    def submit():
        return client.post(url, headers=A, json={"confirmed": True}).json()["ticket"]

    assert submit() == submit()
    assert not client.get("/api/workspace", headers=B).json()["turns"]
    client.delete("/api/workspace", headers=A)
    assert not client.get("/api/workspace", headers=A).json()["turns"]


@pytest.mark.parametrize("ext", ["txt", "pdf", "docx"])
def test_ingest(client, ext, monkeypatch):
    line = "The orbital shuttle departs from gate Indigo at noon."
    stream = BytesIO()
    if ext == "pdf":
        canvas = Canvas(stream)
        canvas.drawString(48, 700, line)
        canvas.save()
    elif ext == "docx":
        doc = Document()
        doc.add_paragraph(line)
        doc.save(stream)
    else:
        stream.write(line.encode())
    for _ in range(2):
        assert client.post(
            "/api/documents?name=Shuttle." + ext, headers=A, content=stream.getvalue()
        ).is_success
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(
        providers.httpx, "post", lambda *a, **k: pytest.fail("unexpected egress")
    )
    answer = ask(client, "Where does the orbital shuttle depart from?")
    assert "Indigo" in answer["answer"]
    assert not answer["sources"][0]["demo"]
    assert len(client.get("/api/workspace", headers=A).json()["docs"]) == 6
    monkeypatch.delenv("GROQ_API_KEY")
    assert "Indigo" not in ask(client, "orbital shuttle", B)["answer"]
    client.delete("/api/workspace", headers=A)
    assert len(client.get("/api/workspace", headers=A).json()["docs"]) == 5


def test_limits(client):
    assert client.get("/api/workspace").status_code == 422
    for name in ["bad.exe", "../path.txt", "bad.pdf", "bad.docx"]:
        assert (
            client.post(
                "/api/documents", params={"name": name}, headers=A, content=b"bad"
            ).status_code
            >= 400
        )
    assert (
        client.post(
            "/api/documents?name=a.txt", headers=A, content=b"x" * 2000001
        ).status_code
        == 413
    )


def test_public_search_boundary(client, monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "dummy")
    requests = []

    def post(url, **kwargs):
        requests.append(kwargs["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "results": [
                    {
                        "url": "https://support.google.com.evil.test/",
                        "content": "fake",
                        "score": 1,
                    },
                    {
                        "url": "https://support.google.com/unrelated",
                        "content": "Change the font size on a mobile device.",
                        "score": 0.99,
                    },
                    {
                        "url": "https://support.google.com/chrome",
                        "content": "To clear Chrome cache open Clear browsing data in Chrome settings.",
                        "score": 0.9,
                    },
                ]
            },
        )

    monkeypatch.setattr(providers.httpx, "post", post)
    result = ask(client, "Clear Chrome cache for secret.project.local")
    assert result["kind"] == "web"
    assert requests == [
        {
            "query": "clear cache Chrome desktop",
            "include_domains": ["support.google.com"],
            "max_results": 3,
        }
    ]
    assert result["sources"][0]["url"] == "https://support.google.com/chrome"


def test_groq_cannot_inject_text(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "dummy")

    def post(url, **kwargs):
        assert "private-id" not in str(kwargs["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "invented policy"}}]},
        )

    monkeypatch.setattr(providers.httpx, "post", post)
    result = ask(client, "How do I reset my password? private-id")
    assert result["answer"] == result["sources"][0]["text"]


def test_command_reference(client, monkeypatch):
    def get(url, params, timeout):
        assert params["search"] == "ipconfig"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "results": [
                    {
                        "url": "https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/ipconfig",
                        "description": "In this article Displays network configuration values. Next sentence.",
                    }
                ]
            },
        )

    monkeypatch.setattr(providers.httpx, "get", get)
    assert ask(client, "What does ipconfig do?")["kind"] == "web"
    assert providers.command_reference("private-host") is None
