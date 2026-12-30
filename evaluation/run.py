"""Run a deterministic offline smoke benchmark against a fresh seed index."""

import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from app.graph import build
from app.library import Library
from app.model import Encoder

CASES = [
    (
        "I forgot my password. How do I recover access?",
        "Account security",
        "14 characters",
    ),
    ("My authenticator phone was lost", "Account security", "4400"),
    ("How do I report a suspicious email?", "Account security", "Report phishing"),
    ("How do I connect to the VPN?", "Remote access", "Northstar"),
    ("VPN error 809 keeps coming back", "Remote access", "trusted network"),
    ("How do I request a new laptop?", "Device handbook", "manager"),
    ("Can I get permanent admin rights?", "Device handbook", "prohibited"),
    ("My company laptop was stolen", "Device handbook", "7711"),
    ("Can visitors use wireless internet?", "Office network", "Atlas-Guest"),
    ("Where can I set up the office printer?", "Office network", "badge"),
    ("How much annual leave do I get?", "Time off", "22 days"),
    ("What do I do if I am sick?", "Time off", "shift"),
    ("PTO?", "Time off", "22 days"),
    ("I'm locked out", "Account security", "unlock"),
    ("How much is the dental reimbursement?", None, None),
    ("Who won the football world cup?", None, None),
    ("What are the cafeteria hours?", None, None),
    ("How do I clear the Chrome cache?", None, None),
    ("What is the CEO's salary?", None, None),
    ("What is our VPN vendor contract price?", None, None),
]


def main():
    for key in ["GROQ_API_KEY", "TAVILY_API_KEY"]:
        os.environ.pop(key, None)
    with TemporaryDirectory() as tmp:
        graph = build(Library(Path(tmp) / "eval.db", Encoder()))
        lines = []
        elapsed = []
        correct = abstained = quoted = answered = positive = 0
        for question, doc, phrase in CASES:
            start = perf_counter()
            s = graph.invoke({"owner": "test", "question": question})
            elapsed.append(1000 * (perf_counter() - start))
            hit = s.get("sources", [{}])[0]
            if doc:
                positive += 1
                passed = (
                    hit.get("name") == doc + ".txt"
                    and phrase.lower() in s["answer"].lower()
                )
                correct += passed
            else:
                passed = s["kind"] == "abstain"
                abstained += passed
            if hit:
                answered += 1
                quoted += s["answer"] == hit["text"]
            lines.append(
                f"| {question} | {phrase or 'Abstain'} | {hit.get('name', '—')} | {hit.get('score', '—')} | {'yes' if s.get('retried') else 'no'} | {'Pass' if passed else 'Miss'} |"
            )
        negative = len(CASES) - positive
        report = (
            f"""# Retrieval evaluation

See the separate [live provider evaluation](live-results.md) for Groq and Tavily.

Local CPU, one warm model, fresh synthetic index, providers disabled. Median graph time {median(elapsed):.1f} ms, excluding startup and HTTP.

* Correct top source and required substring in answer — {correct}/{positive}
* Correct abstentions — {abstained}/{negative}
* Exact quote fidelity among cited responses — {quoted}/{answered}

Small developer-written regression set, used for tuning. Exact quotation checks provenance, not relevance, completeness or factual truth. No claim of production accuracy or live vendor quality.

| Question | Required | Source | Cosine | Retry | Result |
|---|---|---|---|---|---|
"""
            + "\n".join(lines)
            + "\n"
        )
        Path("evaluation/results.md").write_text(report, encoding="utf-8")
        print(report.encode("ascii", "replace").decode())


if __name__ == "__main__":
    main()
