# ResolveAI design record

## Audit before implementation

Read [entbappy's Enterprise IT Support Agentic RAG Copilot at 13c28dd](https://github.com/entbappy/Enterprise-IT-Support-Agentic-RAG-Copilot/tree/13c28ddef1610fafb82d17ae0fac20ece35d33bb) under Apache 2.0. Credit for the starting workflow goes to that project. ResolveAI independently implements the idea. No upstream code, UI, documents, database or notebook is bundled.

* requirements.txt and app/api/routes.py pair FastAPI/Jinja and static JS with admin-key uploads, pypdf, python-docx and LangChain splitters. Uploads are saved by basename. The tree includes an upload and audit DB. Keep runtime data outside version control and parse bounded content in memory.
* app/rag/vectorstore.py provisions Pinecone and uses OpenAIEmbeddings even though the dimension helper knows MiniLM. A dimension change can delete the existing index. Use local normalized MiniLM vectors in SQLite with model version checks. Linear scans are appropriate for hundreds of chunks and avoid a second service and distributed writes. Revisit pgvector with tenant filters at scale.
* app/rag/workflow.py routes direct or KB, grades retrieval, calls Tavily with current_query, grades web results and loops via rewrite up to a limit. It returns citations and traces. Retry locally first. Restrict web queries to a finite public vocabulary. Bind citations to quoted evidence in code. Groq can select relevant lines from synthetic evidence without inventing policy.
* app/services/audit.py logs time, question, source and trace. Chat takes a question without a persistent thread. No confirmed ticket workflow or automated test suite in the audited tree. Scope history, uploads and tickets by random browser capability. Record decisions, never model reasoning or secrets.

## Four-day scope

1. app/ and corpus/ for parsing, deterministic chunking, embeddings and SQLite. Verify synthetic TXT, DOCX and text PDF.
2. app/ graph and API for routing, grading, one rewrite, restricted public lookup, evidence quotes, history, logs and explicit ticket confirmation. Verify isolation and failure paths in tests/.
3. web/ for responsive React/Tailwind workspace and source inspection. Run evaluation/ on held-out phrasing.
4. Docker, CI, docs/, deployment and smoke tests. Defer SSO, OCR, multi-user queues, live service desk integration, streaming and cross-encoder reranking. Tickets are local records. History is a transcript, not implicit permission to share previous turns.

## Boundaries

```mermaid
flowchart LR
 Browser[React workspace] --> API[FastAPI]
 API --> Parser[Bounded file extraction]
 Parser --> Model[MiniLM ONNX]
 Model --> DB[(SQLite)]
 API --> Graph[LangGraph]
 Graph --> Model
 Graph --> DB
 Graph -->|fixed phrase only| Tavily
 Graph -->|seed evidence only, optional| Groq
 API -->|confirmed ticket| DB
```

```mermaid
flowchart TD
 Route -->|greeting or ticket intent| Respond
 Route --> Retrieve --> Grade
 Grade -->|weak, first pass| Rewrite --> Retrieve
 Grade -->|supported| Quote
 Grade -->|still weak| Public{Approved topic and key?}
 Public -->|yes| Search --> Check
 Check -->|supported| Quote
 Check -->|weak| Abstain
 Public -->|no| Abstain
 Abstain --> Offer
 Offer -->|explicit user action| Ticket
```

## Hosting decision

A single Docker image serves the SPA and API on one origin. [HF Spaces](https://huggingface.co/docs/hub/spaces-overview) returned HTTP 402 for Docker creation on this account and required PRO. Selected Render Free instead. Bake weights and reseed the demo on boot. [Render free](https://render.com/docs/free) sleeps after 15 idle minutes and loses filesystem state, with little headroom for model loading. [Railway Hobby](https://railway.com/pricing) has a $5 monthly usage minimum and metered costs. Mount a volume for durable SQLite, keep one replica. Never treat the public demo as storage for real employee information.

