"""
Web plagiarism support: DuckDuckGo search (no API key), fetch top result pages,
extract readable text for similarity comparison. Results cached via DB.
"""
import hashlib
import json
import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

# Lazy import duckduckgo to avoid import cost if unused
_ddg_available = True


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8", errors="ignore")).hexdigest()


def search_web_ddg(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Returns list of {title, url, snippet} using duckduckgo-search.
    """
    global _ddg_available
    if not _ddg_available:
        return []
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        _ddg_available = False
        return []

    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(
                    {
                        "title": r.get("title", ""),
                        "url": r.get("href", r.get("url", "")),
                        "snippet": r.get("body", ""),
                    }
                )
                if len(results) >= max_results:
                    break
    except Exception:
        pass
    time.sleep(0.3)  # light throttle for local / ethical scraping
    return results


def fetch_page_text(url: str, timeout: int = 8) -> str:
    """Fetch URL and extract main text (best-effort)."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return ""
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; PlagiarismDetector/1.0; +research)"
        }
        r = requests.get(url, timeout=timeout, headers=headers)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        text = re.sub(r"\s+", " ", text)
        return text[:50000]
    except Exception:
        return ""


def get_cached_or_search(
    query: str,
    cache_get,
    cache_set,
    max_results: int = 5,
) -> List[Dict[str, Any]]:
    """
    cache_get(query_hash) -> Optional[str JSON]
    cache_set(query_hash, json_str)
    """
    qh = _query_hash(query)
    raw = cache_get(qh)
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

    items = search_web_ddg(query, max_results=max_results)
    for it in items:
        u = it.get("url") or ""
        if u and not it.get("page_text"):
            it["page_text"] = fetch_page_text(u)

    try:
        cache_set(qh, json.dumps(items))
    except Exception:
        pass
    return items


def merge_snippets_for_compare(items: List[Dict[str, Any]]) -> str:
    """Combine snippets + page excerpts for TF-IDF / semantic compare."""
    chunks = []
    for it in items:
        chunks.append(it.get("snippet", "") or "")
        chunks.append((it.get("page_text") or "")[:8000])
    return " ".join(chunks)
