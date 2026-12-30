# Interview walkthrough and rebuild plan

## A 45-second explanation

ResolveAI answers questions about a fictional company. I wanted a recruiter to see why an answer was chosen and what happens when the system lacks evidence. The graph searches a local vector index, grades the match, rewrites once and either quotes evidence, tries an approved vendor lookup or abstains. Users can inspect the source and confirm a ticket. I chose CPU embeddings and SQLite to make a small public demo reproducible. Groq and Tavily are optional. I measured retrieval and abstention separately because a relevant-sounding answer can still be wrong.

## Trace one request

1. In web/src.jsx, ask sends the browser capability, a thread UUID and a question. app/main.py validates them and hashes the capability. The thread groups messages but grants no access.
2. Follow build in app/graph.py. The StateGraph merges node updates into State. The trace reducer concatenates events. A greeting exits early. Ordinary requests reach retrieve.
3. In app/model.py, tokenization produces IDs, type IDs and masks. ONNX returns a hidden vector for every token. Multiply by the attention mask to ignore padding, sum and divide by the token count. L2-normalize so dot product equals cosine similarity.
4. In app/library.py, SQL selects only shared and workspace chunks. Each vector has 384 float32 values, or 1,536 bytes before database overhead. Compare each vector against the query. Retain three candidates and grade the first.
5. In grade, the cosine threshold is 0.53, relaxed to 0.32 with lexical overlap. Certain terms such as price require direct coverage. These are heuristics. A score is not a calibrated probability.
6. For “PTO?” the initial search is weak. The single rewrite expands the acronym. The graph returns the time-off policy and its locator. For a contract-price question the missing price evidence blocks a misleading setup answer. Unsuccessful second attempts can only reach fallback.
7. The API stores the question, source snapshot, decision trace and reply. An explicit confirmation endpoint performs a scoped UPDATE with COALESCE and RETURNING. Two clicks yield one ticket ID. Real service desk writes would need an outbox and a downstream idempotency key.

## Be ready to defend decisions

**Why LangGraph instead of a loop?** The state transitions make the retry boundary, side effects and exit conditions inspectable. A simple function would also work for a single search. Each node here can be tested without invoking an LLM.

**Is this generative RAG?** The default product uses retrieval and extractive answers. Groq optionally selects sentences from the synthetic corpus. It cannot author policy or submit tickets. A future synthesis stage would need claim-level citations, refusal tests and a reviewed data-sharing policy.

**Why avoid passing a sanitized question to web search?** Redaction cannot anticipate every internal identifier. The server chooses from constants. It trades topic coverage for a request body that can be inspected in full. Exact command pages or allowlisted vendor URLs narrow the evidence source. These checks cannot guarantee vendor correctness.

**Why SQLite?** The seed index is tiny. A linear scan costs O(n × 384) and scoped reads precede ranking. SQLite transactions keep chunks and metadata together. Write contention, larger corpora and multiple replicas would motivate PostgreSQL, pgvector and explicit tenant authorization.

**How would you measure improvement?** Freeze an unseen set grouped by intent. Include near misses, conflicting policies, typos, multi-hop questions and malicious documents. Measure recall@3, top-1 passage accuracy, abstention precision and recall, answer support by human review, latency percentiles and provider cost. Compare lexical search, dense search and hybrid ranking on identical cases.

**What failed during development?** A visitor wireless paraphrase was missed and a VPN contract question matched the setup guide. A synonym and a required-term rule fixed those regressions. The 20 examples were used for tuning. They are too few and too familiar to establish generalization.

**What changes before real enterprise use?** Add authenticated identities, document ACLs enforced before ranking, sandboxed parsing, retention and deletion auditing, encryption, durable backups and rate limits by identity. Review tracing and provider data handling. Require human approval for external actions. Detect stale or conflicting policy versions.

## Rebuild independently

| Milestone | Exercise | Acceptance check |
|---|---|---|
| 1 | Write a CLI to extract paragraphs, compute embeddings and calculate dot products | A paraphrased password question finds the reset section |
| 2 | Add SQLite, owner filters and transactional file replacement | Upload the same file twice and observe one copy. Another workspace sees none |
| 3 | Draw the graph from memory, then implement nodes and traces | An unknown query performs exactly two retrievals and stops |
| 4 | Stub the web and Groq clients | Inject a secret marker, inspect every outgoing payload and verify the marker is absent |
| 5 | Add API persistence and ticket confirmation | Replay the confirmation, then retry under a different workspace |
| 6 | Build the UI around source inspection, history and recovery | Use a narrow screen, reload, reopen a conversation and inspect its citation |
| 7 | Freeze an evaluation set before changing thresholds | Report misses alongside successful examples and discuss limitations |
| 8 | Build one container and check it on a cold host | Verify readiness, an internal answer, a public lookup and abstention |

For interviews, demonstrate the failure path as well as the happy path. Describe which work you personally rebuilt and what assistance you used.
