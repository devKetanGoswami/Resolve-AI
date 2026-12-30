"""Opt-in checks against the public service. No local provider keys needed."""

import secrets
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

BASE = "https://resolveai-atlas.onrender.com"
CASES = [
    ("Groq", "How do I connect to the VPN?", "Remote access.txt", "Northstar"),
    ("Groq", "PTO?", "Time off.txt", "22 days"),
    ("Tavily", "How do I clear the Chrome cache?", "support.google.com", "cache"),
    (
        "Tavily",
        "How do I set up Outlook automatic replies?",
        "support.microsoft.com",
        "automatic replies",
    ),
    ("Control", "What is our VPN contract price?", "", ""),
]


def check(result, provider, expected, phrase):
    trace = result["trace"]
    sources = result["sources"]
    if provider == "Control":
        return (
            result["kind"] == "abstain"
            and not sources
            and "No approved public search topic" in trace
        )
    if len(sources) != 1:
        return False
    hit = sources[0]
    answer = result["answer"]
    if phrase.casefold() not in answer.casefold():
        return False
    if provider == "Groq":
        return (
            result["kind"] == "internal"
            and "Groq selected evidence" in trace
            and hit["name"] == expected
            and hit["demo"]
            and all(part in hit["text"] for part in answer.split(". … "))
        )
    url = urlsplit(hit.get("url", ""))
    return (
        result["kind"] == "web"
        and "Approved public search" in trace
        and url.scheme == "https"
        and url.netloc == expected
        and answer == hit["text"]
        and "Rewrite · 1 of 1" in trace
    )


def main():
    rows = []
    successes = 0
    with httpx.Client(
        base_url=BASE + "/api/",
        headers={"X-Workspace": secrets.token_hex(32)},
        timeout=90,
    ) as client:
        health = client.get("health").raise_for_status().json()
        if not all(health.get(k) is True for k in ("ready", "groq", "tavily")):
            raise SystemExit(
                "Both providers must be configured on the running deployment."
            )
        stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        try:
            for provider, question, expected, phrase in CASES:
                start = perf_counter()
                result = (
                    client.post(
                        "ask", json={"thread": str(uuid4()), "question": question}
                    )
                    .raise_for_status()
                    .json()
                )
                elapsed = perf_counter() - start
                passed = check(result, provider, expected, phrase)
                successes += passed
                status = "Pass" if passed else "Miss"
                print(
                    provider,
                    status,
                    result["kind"],
                    ascii(result["trace"][-1]),
                    flush=True,
                )
                rows.append(
                    f"| {provider} | {question} | {expected or 'Abstain'} | {result['kind']} | {elapsed:.2f} | {status} |"
                )
        finally:
            client.delete("workspace").raise_for_status()
    report = (
        f"""# Live integration evaluation

[Render deployment]({BASE}) · {stamp} · {successes}/{len(CASES)} checks passed

| Path | Synthetic question | Expected evidence | Route | Seconds | Result |
|---|---|---|---|---:|---|
"""
        + "\n".join(rows)
        + """

Groq must select text from the expected sample, preserve the target phrase and emit the selection trace. A local quote alone fails. Tavily must return the expected HTTPS vendor domain after a rewrite, with the target phrase and a matching excerpt. Microsoft Learn cannot satisfy this check. The control must abstain with no approved search topic.

Times include the public HTTP round trip after readiness. Each question runs once in a fresh thread. The temporary workspace is deleted. These checks measure integration behavior on a small sample. They do not measure general answer accuracy or provider availability over time.
"""
    )
    Path("evaluation/live-results.md").write_text(report, encoding="utf-8")
    if successes != len(CASES):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
