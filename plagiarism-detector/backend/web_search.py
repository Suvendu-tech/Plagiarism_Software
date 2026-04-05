"""
Web plagiarism support: DuckDuckGo search (no API key), fetch top result pages,
extract readable text for similarity comparison. Results cached via DB.
"""
import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

import requests
from bs4 import BeautifulSoup

# Lazy import duckduckgo to avoid import cost if unused
_ddg_available = True


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8", errors="ignore")).hexdigest()


def _ddg_text(ddgs, query: str, max_results: int) -> List[Dict[str, Any]]:
    """
    duckduckgo-search has changed call signatures over time; keep this tolerant.
    Returns a concrete list (not a generator).
    """
    # Prefer "lite" backend where supported; tends to be more stable for server-side use.
    try:
        return list(ddgs.text(query, max_results=max_results, backend="lite"))  # type: ignore[arg-type]
    except TypeError:
        # Older/newer versions may not support backend kwarg.
        return list(ddgs.text(query, max_results=max_results))  # type: ignore[arg-type]


def _unwrap_ddg_redirect(href: str) -> str:
    """
    DuckDuckGo HTML can return redirect URLs like:
      https://duckduckgo.com/l/?uddg=<encoded>
    Return the underlying target if possible.
    """
    try:
        if not href:
            return ""
        p = urlparse(href)
        if p.netloc.lower().endswith("duckduckgo.com") and p.path.startswith("/l/"):
            qs = parse_qs(p.query)
            uddg = qs.get("uddg", [None])[0]
            if uddg:
                return unquote(uddg)
        return href
    except Exception:
        return href or ""


def _ddg_html_search(query: str, max_results: int = 5, timeout: int = 10) -> List[Dict[str, Any]]:
    """
    Fallback search (no API key) by requesting DuckDuckGo's HTML results page.
    This is used when the duckduckgo-search library errors in some environments.
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; PlagiarismDetector/1.0; +research)",
            "Accept-Language": "en-US,en;q=0.9",
        }
        r = requests.get(
            "https://duckduckgo.com/html/",
            params={"q": query},
            headers=headers,
            timeout=timeout,
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")

        out: List[Dict[str, Any]] = []
        for a in soup.select("a.result__a"):
            href = (a.get("href") or "").strip()
            url = _unwrap_ddg_redirect(href)
            title = a.get_text(" ", strip=True)
            if not url:
                continue

            # Try to locate snippet near the anchor
            snippet = ""
            parent = a.find_parent(class_="result__body")
            if parent is not None:
                sn = parent.select_one(".result__snippet")
                if sn is not None:
                    snippet = sn.get_text(" ", strip=True)

            out.append({"title": title, "url": url, "snippet": snippet})
            if len(out) >= max_results:
                break
        return out
    except Exception as e:
        print(f"[web_search] DDG HTML fallback failed: {e!s}")
        return []


def _serper_search(query: str, max_results: int = 5, timeout: int = 12) -> List[Dict[str, Any]]:
    """
    Optional paid/free-tier provider (more reliable than DDG scraping):
    https://serper.dev/ (Google Search API)
    Requires env var SERPER_API_KEY.
    """
    api_key = (os.environ.get("SERPER_API_KEY") or "").strip()
    if not api_key:
        return []
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={
                "X-API-KEY": api_key,
                "Content-Type": "application/json",
            },
            json={"q": query, "num": max_results},
            timeout=timeout,
        )
        r.raise_for_status()
        data = r.json() if r.content else {}
        organic = data.get("organic") or []
        out: List[Dict[str, Any]] = []
        for it in organic:
            out.append(
                {
                    "title": it.get("title", "") or "",
                    "url": it.get("link", "") or "",
                    "snippet": it.get("snippet", "") or "",
                }
            )
            if len(out) >= max_results:
                break
        return [x for x in out if x.get("url")]
    except Exception as e:
        print(f"[web_search] Serper search failed: {e!s}")
        return []


def search_web(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Search provider router.
    - If SERPER_API_KEY is set: use Serper (Google) for higher reliability.
    - Else: fall back to DuckDuckGo best-effort (may be rate-limited in some networks).
    """
    res = _serper_search(query, max_results=max_results)
    if res:
        return res
    return search_web_ddg(query, max_results=max_results)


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

    results: List[Dict[str, Any]] = []
    last_exc: Optional[Exception] = None

    # Important: some environments produce "Exception occurred in previous call."
    # Creating a fresh DDGS instance per attempt improves recovery.
    for attempt in range(3):
        try:
            with DDGS() as ddgs:
                raw = _ddg_text(ddgs, query, max_results=max_results)
                for r in raw:
                    results.append(
                        {
                            "title": r.get("title", ""),
                            "url": r.get("href", r.get("url", "")),
                            "snippet": r.get("body", ""),
                        }
                    )
                    if len(results) >= max_results:
                        break
            if results:
                break
        except Exception as e:
            last_exc = e
            time.sleep(0.6 + 0.6 * attempt)

    if not results and last_exc is not None:
        print(f"[web_search] DDG search failed: {last_exc!s}")

    # If the library path fails, fall back to HTML scraping (still no API key).
    # Note: some networks return a bot-check page (HTTP 202), in which case this may still be empty.
    if not results:
        results = _ddg_html_search(query, max_results=max_results)
    time.sleep(0.3)  # light throttle for local / ethical scraping
    return results


def fetch_page_title_and_text(url: str, timeout: int = 8) -> Tuple[str, str]:
    """Fetch URL; return (title, plain_text) for comparison. Empty strings on failure."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return "", ""
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; PlagiarismDetector/1.0; +research)"
        }
        r = requests.get(url, timeout=timeout, headers=headers)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "lxml")
        title = ""
        if soup.title and soup.title.string:
            title = (soup.title.string or "").strip()
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        text = re.sub(r"\s+", " ", text)
        return title, text[:50000]
    except Exception:
        return "", ""


def fetch_page_text(url: str, timeout: int = 8) -> str:
    """Fetch URL and extract main text (best-effort)."""
    _, t = fetch_page_title_and_text(url, timeout=timeout)
    return t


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
            cached = json.loads(raw)
            # If we previously cached an empty result (often due to transient DDG
            # failure), treat it as a cache miss so the next run can recover.
            if isinstance(cached, list) and len(cached) == 0:
                cached = None
            if cached is not None:
                return cached
        except json.JSONDecodeError:
            pass

    items = search_web(query, max_results=max_results)
    for it in items:
        u = it.get("url") or ""
        if u and not it.get("page_text"):
            it["page_text"] = fetch_page_text(u)

    try:
        # Avoid permanently caching empty results; DDG failures are often transient.
        if items:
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
