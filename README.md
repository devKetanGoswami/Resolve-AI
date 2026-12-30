# ResolveAI

[Open the live demo](https://resolveai-atlas.onrender.com) · [Architecture and reference audit](docs/design.md) · [Live evaluation](evaluation/live-results.md) · [Offline benchmark](evaluation/results.md) · [Interview and rebuild guide](docs/interview.md)

ResolveAI answers employee support questions from fictional Atlas handbooks. It returns a verifiable passage, retries a weak search once and offers a confirmed local ticket when evidence runs out. Expand **Agent trace** to see the actual route and evidence score.

**Synthetic data only.** Render Free may take a minute to wake up. Its filesystem is ephemeral, so chats, uploads and tickets can disappear when it sleeps, restarts or redeploys. The five sample handbooks load at startup.

## Two-minute demo

1. Select **Remote work**. Click **[1]** to inspect the exact passage and section.
2. Ask **PTO?** and expand the trace. The rewrite expands an acronym into a leave query.
3. Ask **What does ipconfig do?** for a fixed public Microsoft Learn search. If unavailable, expect an abstention.
4. Ask **What is our VPN vendor contract price?** The handbook covers setup, not pricing. Select **Open ticket**, review the text and confirm. Find the resulting record under **My tickets**. No external message is sent.
5. Upload a synthetic text file containing “The orbital shuttle departs from gate Indigo at noon.” Ask where the orbital shuttle departs. Use **Demo guide → Clear workspace** to remove your demo data.

## Architecture

```mermaid
flowchart LR
 UI[React + Tailwind] --> API[FastAPI]
 API --> Ingest[PDF / DOCX / TXT]
 Ingest --> Model[MiniLM on CPU]
 Model --> Store[(SQLite)]
 API --> Graph[LangGraph]
 Graph --> Model
 Graph --> Store
 Graph -->|fixed terms| Web[Microsoft Learn / Tavily]
 Graph -->|sample sentences only| Groq
 API -->|confirmation| Store
```

| File | Responsibility |
|---|---|
| [app/main.py](app/main.py) | Serves the built UI, validates requests, scopes records, saves turns and commits tickets |
| [app/library.py](app/library.py) | Extracts paragraphs or PDF pages, chunks text, atomically replaces named uploads and ranks scoped vectors |
| [app/model.py](app/model.py) | Downloads pinned [Sentence Transformers MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) assets and runs the quantized ONNX export with masked mean pooling and L2 normalization |
| [app/graph.py](app/graph.py) | Routes greetings and escalation directly, retrieves three candidates, checks the top result, rewrites once and falls back safely |
| [app/providers.py](app/providers.py) | Constrains network requests, verifies result URLs and maps optional model output back to source sentences |
| [web/src.jsx](web/src.jsx) | Manages threads, citations, traces, uploads and the confirmation dialog |
| [corpus/](corpus/) | Five original synthetic enterprise documents, twelve passages |

The exact vector scan uses NumPy over SQLite BLOBs. One workspace can add up to 480 passages. A single transactional store keeps the small demo easy to rebuild. The [design record](docs/design.md) covers alternatives, milestones, limitations and a control-flow diagram.

## Run locally

Use Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 22. Run from the repository root. The first setup needs internet for packages and model assets.

```sh
git clone https://github.com/devKetanGoswami/Resolve-AI.git
cd Resolve-AI
uv sync --frozen
uv run python -m app.model
cd web
npm ci
npm run build
cd ..
uv run uvicorn app.main:app --host 127.0.0.1 --port 7860
```

Open [the app](http://127.0.0.1:7860) or [OpenAPI](http://127.0.0.1:7860/docs). Rebuild the web bundle after frontend edits. If startup cannot find the tokenizer, run the model command from the project root. For a missing UI, build the frontend and restart the API.

### Configuration

No API key is required. For optional features, copy [.env.example](.env.example) to a local ignored `.env` or use the host's secret settings. Never use frontend variables for keys. Leave third-party tracing disabled.

| Setting | Behavior |
|---|---|
| DB_PATH | Defaults to data/resolve.db. Point at a writable persistent volume for durability |
| GROQ_API_KEY and GROQ_MODEL | Optional sentence selection for sample passages. Defaults to openai/gpt-oss-20b. Invalid responses fall back to the original passage |
| TAVILY_API_KEY | Optional vendor search for Chrome cache, Teams microphone and Outlook automatic replies |

Groq receives only a list of sample sentences. Search requests use hardcoded phrases only. Neither service receives a raw question, chat history, ticket, upload or filename. The public lookup can reveal which predefined topic was selected. A vendor response is quoted as untrusted text. Only approved HTTPS links are shown. Without API keys the app runs extractive answers with key-free Learn lookups for ipconfig, nslookup, hostname and tracert.

## Tests and evaluation

```sh
uv run ruff check app tests evaluation
uv run python -m pytest -q
uv run python -m evaluation.run
```

Eleven tests cover parsing, scope, confirmation, retry limits, vendor boundaries, malformed model output and the live evaluation checks. Tests use real embeddings, temporary SQLite databases and mocked vendor calls. The evaluation rewrites [the offline results table](evaluation/results.md) with individual cases and warm latency.

### Live provider checks

[Render verification](evaluation/live-results.md) passed **5/5** after the provider update. Groq selected evidence for VPN and PTO, Tavily cited Google and Microsoft support pages, and the unsupported contract-price request triggered an abstention. The public service uses Groq for sentence selection and compares up to three eligible Tavily passages locally. To try the web route, ask **How do I clear the Chrome cache?**

For a service you operate, add the two provider keys in Render under **Environment → Environment Variables** and choose **Save and deploy**. Keep them out of Git, chat, screenshots and frontend builds. Use dedicated keys with usage limits for public deployments. The health endpoint reports configuration flags only. It cannot validate credentials.

With both providers enabled, the operator can run `uv run python -m evaluation.live` against the public demo. This opt-in command uses provider quota, requires no local keys and writes `evaluation/live-results.md`. It checks two Groq selections, two Tavily citations and one abstention, then clears its own temporary workspace. CI never runs the live command.

### Offline results

| Development check | Result |
|---|---:|
| Right document plus expected answer phrase | 14/14 |
| Correct abstention | 6/6 |
| Exact match between cited passage and answer | 14/14 |

This small set informed tuning. It does not estimate production accuracy. External quality and end-to-end latency require separate measurement.

## API and data boundaries

A random 256-bit bearer value is generated in local storage and sent as `X-Workspace` (64 lowercase hex characters). The server stores its SHA-256 digest. Treat the value as sensitive. Anyone with access to that browser profile can read its workspace. This demo has no SSO or enterprise roles.

| Endpoint | Purpose |
|---|---|
| GET /api/health | Readiness and configured capabilities, no key values |
| GET /api/workspace | Scoped transcripts, ticket IDs, traces and document inventory |
| POST /api/documents?name=guide.txt | Raw file bytes with Content-Length. A matching name replaces that workspace's upload |
| POST /api/ask | JSON with question (up to 600 characters) and thread (UUID). Each turn is evaluated independently |
| POST /api/turns/{id}/ticket | Requires `{"confirmed":true}`. Repeated confirmation returns the same ID |
| DELETE /api/workspace | Removes this workspace's turns, local tickets and uploads |

Limits include 2 MB per request, 10 uploads, 48 chunks per file and 30 PDF pages. Use UTF-8 TXT, ordinary DOCX or text PDFs. Scans require OCR elsewhere. Original bytes are discarded. Extracted text, questions and cited snapshots remain in SQLite until cleared or storage resets. The process has a shared 60 POST requests/minute limit. It is unsuitable for untrusted enterprise uploads without parser isolation, authentication, per-user quotas, retention controls and monitoring.

## Deployment

```sh
docker build -t resolveai .
docker run --rm -p 7860:7860 -v resolve-data:/srv/data resolveai
```

The [Dockerfile](Dockerfile) builds React once, downloads weights during build, runs a single non-root worker and reads PORT. [render.yaml](render.yaml) describes a free service. Use /api/health for readiness. Verify the deployed commit after pushing, especially for public Git URLs without a GitHub webhook. [Render's free tier](https://render.com/docs/free) sleeps after 15 minutes of inactivity. For durable deployments mount a disk at /srv/data or move to managed PostgreSQL before scaling replicas.

## Acknowledgments

The [Enterprise IT Support Agentic RAG Copilot](https://github.com/entbappy/Enterprise-IT-Support-Agentic-RAG-Copilot) by entbappy inspired the workflow. The [reference license](https://github.com/entbappy/Enterprise-IT-Support-Agentic-RAG-Copilot/blob/13c28ddef1610fafb82d17ae0fac20ece35d33bb/LICENSE) is Apache 2.0. This repository contains an independent implementation and synthetic examples. Model assets are downloaded from the upstream Sentence Transformers repository at a pinned revision and are subject to its license.
