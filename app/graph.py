"""A bounded support workflow. Only the API can create tickets."""

import operator
import re
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from . import providers

ALIASES = {
    "wireless internet": "guest wifi",
    "pto": "annual leave vacation allowance",
    "2fa": "MFA authenticator phone",
    "wfh": "remote access VPN",
    "pwd": "password reset",
    "phish": "report phishing email",
    "locked out": "unlock account password",
    "new notebook": "replacement laptop",
}
TOPICS = {
    "chrome": ("cache", "cookies"),
    "teams": ("microphone", "mic"),
    "outlook": ("automatic replies", "out of office"),
}


class State(TypedDict, total=False):
    owner: str
    question: str
    query: str
    kind: str
    hits: list
    supported: bool
    retried: bool
    answer: str
    sources: list
    trace: Annotated[list, operator.add]


def route(s):
    q = s["question"].lower()
    if re.fullmatch(r"(hi|hello|hey|thanks|thank you)[!.? ]*", q):
        return dict(
            kind="greeting",
            trace=["Greeting"],
            answer="Hello! Ask me about Atlas policies, account access or device support.",
        )
    if re.search(
        r"\b(escalate|human agent|(?:open|create|raise|file|submit) (?:a |an |support |a support )?ticket)\b",
        q,
    ):
        return dict(
            kind="escalation",
            trace=["Human support requested"],
            answer="I can save this request as a local demo ticket. Review the message before confirming.",
        )
    return dict(query=q, trace=["Knowledge base route"])


def rewrite(s):
    q = s["query"]
    for term, expansion in ALIASES.items():
        q = re.sub(r"\b" + term + r"\b", expansion, q)
    q = re.sub(
        r"\b(how|can|could|you|do|i|please|my|the|is|what|a|to|help|me|with)\b", " ", q
    )
    return dict(
        query=" ".join(q.split()) or "unspecified request",
        retried=True,
        trace=["Rewrite · 1 of 1"],
    )


def grade(s):
    hit = s["hits"][0]
    score = hit["score"]
    terms = set(re.findall(r"[a-z0-9]{3,}", s["query"])) - set(
        "how can could please what the with for are you where get need have from does want help about".split()
    )
    overlap = terms.intersection(re.findall(r"[a-z0-9]{3,}", hit["text"].lower()))
    required = terms & {
        "price",
        "cost",
        "fee",
        "salary",
        "contract",
        "budget",
        "deadline",
    }
    ok = required.issubset(overlap) and (
        score >= 0.53 or (score >= 0.32 and bool(overlap))
    )
    return dict(
        supported=ok,
        trace=[f"Evidence {'accepted' if ok else 'weak'} · cosine {score:.3f}"],
    )


def respond(s):
    hit = s["hits"][0]
    text, selected = providers.select_lines(hit)
    return dict(
        kind="internal",
        answer=text,
        sources=[hit],
        trace=["Groq selected evidence" if selected else "Quoted local passage"],
    )


def external(s, encoder):
    q = s["question"].lower()
    for command in providers.COMMANDS:
        if re.fullmatch(
            r"(?:what is |what does |define |explain )?(?:the )?"
            + command
            + r"(?: command)?(?: do)?[?.! ]*",
            q,
        ):
            hit = providers.command_reference(command)
            if hit:
                return dict(
                    kind="web",
                    answer=hit["text"],
                    sources=[hit],
                    trace=["Microsoft Learn search", "Verified command reference"],
                )
            break
    for topic, keywords in TOPICS.items():
        if re.search(r"\b" + topic + r"\b", q) and any(k in q for k in keywords):
            hits = providers.search(topic)
            if hits:
                vectors = encoder.encode([s["question"], *(h["text"] for h in hits)])
                scores = vectors[1:] @ vectors[0]
                best = int(scores.argmax())
                hit = hits[best]
                score = float(scores[best])
                if score >= 0.35:
                    return dict(
                        kind="web",
                        answer=hit["text"],
                        sources=[hit],
                        trace=[
                            "Approved public search",
                            f"Vendor evidence · {score:.3f}",
                        ],
                    )
            detail = "Public evidence unavailable or insufficient"
            break
    else:
        detail = "No approved public search topic"
    return dict(
        kind="abstain",
        answer="I couldn't verify an answer. Try a more specific question, add a document or open a demo ticket.",
        trace=[detail, "Abstained"],
    )


def build(library):
    def fallback(s):
        return external(s, library.encoder)

    def retrieve(s):
        hits = library.rank(s["owner"], s["query"])
        return dict(hits=hits, trace=[f"Retrieved {len(hits)} passages"])

    def after_grade(s):
        if s["supported"]:
            return "respond"
        return "fallback" if s.get("retried") else "rewrite"

    graph = StateGraph(State)
    for fn in [route, retrieve, grade, rewrite, respond, fallback]:
        graph.add_node(fn.__name__, fn)
    graph.add_edge(START, "route")
    graph.add_conditional_edges(
        "route", lambda s: END if s.get("answer") else "retrieve"
    )
    graph.add_edge("retrieve", "grade")
    graph.add_conditional_edges("grade", after_grade)
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("respond", END)
    graph.add_edge("fallback", END)
    return graph.compile()
