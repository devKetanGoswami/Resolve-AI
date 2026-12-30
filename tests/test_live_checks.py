"""Verify that local answers and alternate web routes cannot pass live checks."""

from evaluation.live import check


def test_groq_check_requires_selection_and_provenance():
    answer = "Use Northstar."
    result = {
        "kind": "internal",
        "answer": answer,
        "sources": [{"name": "Remote access.txt", "demo": True, "text": answer}],
        "trace": ["Quoted local passage"],
    }
    args = ("Groq", "Remote access.txt", "Northstar")
    assert not check(result, *args)
    result["trace"] = ["Groq selected evidence"]
    assert check(result, *args)
    result["answer"] = "Invented Northstar steps."
    assert not check(result, *args)


def test_tavily_check_requires_vendor_url_and_search_trace():
    hit = {"url": "https://support.google.com/chrome", "text": "Clear cache"}
    result = {
        "kind": "web",
        "answer": hit["text"],
        "sources": [hit],
        "trace": ["Rewrite · 1 of 1", "Microsoft Learn search"],
    }
    args = ("Tavily", "support.google.com", "cache")
    assert not check(result, *args)
    result["trace"][-1] = "Approved public search"
    assert check(result, *args)
    hit["url"] = "https://support.google.com.invalid/"
    assert not check(result, *args)
