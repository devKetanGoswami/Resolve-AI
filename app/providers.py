"""External requests use constants or server-owned demo content exclusively."""

import os
from urllib.parse import urlsplit

import httpx

# Every allowed network search is visible here. Never interpolate user input.
PUBLIC = {
    "chrome": ("clear cache Chrome desktop", "support.google.com"),
    "teams": ("Microsoft Teams troubleshoot microphone", "support.microsoft.com"),
    "outlook": ("Microsoft Outlook automatic replies", "support.microsoft.com"),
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
        for item in response.json()["results"]:
            url = item["url"]
            if urlsplit(url).netloc != domain or not url.startswith(
                "https://" + domain + "/"
            ):
                continue
            excerpt = item["content"][:650].strip()
            if excerpt and float(item["score"]) >= 0.5:
                return dict(
                    name=domain, location="Public documentation", text=excerpt, url=url
                )
    except (httpx.HTTPError, LookupError, TypeError, ValueError, AttributeError):
        return None


def select_lines(hit):
    """Groq may shorten a seed passage, but its own prose is never displayed."""
    key = os.getenv("GROQ_API_KEY")
    original = hit["text"]
    if not key or not hit.get("demo"):
        return original, False
    lines = original.split(". ")
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                "temperature": 0,
                "max_tokens": 64,
                "messages": [
                    {
                        "role": "user",
                        "content": "Select the sentences needed for a complete support procedure. Keep warnings. "
                        "Return only comma-separated zero-based sentence numbers. "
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
    except (httpx.HTTPError, LookupError, TypeError, ValueError, AttributeError):
        pass
    return original, False
