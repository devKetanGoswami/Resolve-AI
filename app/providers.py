"""External requests use constants or server-owned demo content exclusively."""

import logging
import os
from urllib.parse import urlsplit

import httpx

logger = logging.getLogger(__name__)

# Every allowed network search is visible here. Never interpolate user input.
PUBLIC = {
    "chrome": ("clear cache Chrome desktop", "support.google.com"),
    "teams": ("Microsoft Teams troubleshoot microphone", "support.microsoft.com"),
    "outlook": (
        "How to set up automatic replies in Outlook out of office settings",
        "support.microsoft.com",
    ),
}

COMMANDS = ("ipconfig", "nslookup", "hostname", "tracert")


def command_reference(topic):
    """Allow only known commands and the exact Microsoft Learn result page."""
    if topic not in COMMANDS:
        return None
    command = COMMANDS[COMMANDS.index(topic)]
    expected = (
        "https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/"
        + command
    )
    try:
        response = httpx.get(
            "https://learn.microsoft.com/api/search",
            params={"search": command, "locale": "en-us", "$top": 10},
            timeout=6,
        )
        response.raise_for_status()
        for item in response.json()["results"]:
            if item["url"] != expected:
                continue
            text = item["description"].split("In this article")[-1].strip()
            sentence = text.split(". ")[0].rstrip(".")
            if 25 <= len(sentence) <= 500 and "..." not in sentence:
                return dict(
                    name="Microsoft Learn",
                    location=command,
                    text=f"{command} — {sentence}.",
                    url=expected,
                )
    except (httpx.HTTPError, LookupError, TypeError, ValueError, AttributeError):
        return None


def search(topic):
    phrase, domain = PUBLIC[topic]
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return None
    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": phrase, "include_domains": [domain], "max_results": 3},
            timeout=6,
        )
        response.raise_for_status()
        hits = []
        for item in response.json()["results"]:
            url = item["url"]
            if urlsplit(url).netloc != domain or not url.startswith(
                "https://" + domain + "/"
            ):
                continue
            excerpt = item["content"][:650].strip()
            if excerpt and float(item["score"]) >= 0.5:
                hits.append(
                    dict(
                        name=domain,
                        location="Public documentation",
                        text=excerpt,
                        url=url,
                    )
                )
        if not hits:
            logger.warning("Tavily returned no eligible vendor passages")
        return hits
    except httpx.HTTPStatusError as exc:
        logger.warning("Tavily HTTP status %d", exc.response.status_code)
    except (httpx.HTTPError, LookupError, TypeError, ValueError, AttributeError):
        logger.warning("Tavily request or result parsing failed")
    return []


def select_lines(hit):
    """Groq may shorten a seed passage, but its own prose is never displayed."""
    key = os.getenv("GROQ_API_KEY")
    original = hit["text"]
    if not key or not hit.get("demo"):
        return original, False
    lines = original.split(". ")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                **(
                    {"reasoning_effort": "low"}
                    if model.startswith("openai/gpt-oss")
                    else {}
                ),
                "temperature": 0,
                "max_completion_tokens": 512,
                "messages": [
                    {
                        "role": "user",
                        "content": "Select the sentences needed for a complete support procedure. Keep warnings. "
                        "Always include sentence 0. Return only comma-separated zero-based sentence numbers. "
                        + str(list(enumerate(lines))),
                    }
                ],
            },
            timeout=6,
        )
        response.raise_for_status()
        value = response.json()["choices"][0]["message"]["content"]
        indices = sorted(set(int(x) for x in value.split(",")))
        if indices[0] == 0 and indices[-1] < len(lines):
            return ". … ".join(lines[i] for i in indices), True
    except httpx.HTTPStatusError as exc:
        logger.warning("Groq HTTP status %d", exc.response.status_code)
        return original, False
    except (httpx.HTTPError, LookupError, TypeError, ValueError, AttributeError):
        pass
    logger.warning("Groq request or selection validation failed")
    return original, False
