"""
Plagiarism engine: TF-IDF + cosine, n-grams, sentence-transformer semantics,
web search comparison, internal document DB matching.
"""
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from text_extractor import segment_sentences

# Lazy sentence transformer
_st_model = None


def _get_sentence_model():
    global _st_model
    if _st_model is not None:
        return _st_model
    try:
        from sentence_transformers import SentenceTransformer

        _st_model = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        _st_model = False  # type: ignore
    return _st_model if _st_model else None


def ngram_overlap(a: str, b: str, n: int = 3) -> float:
    def grams(s: str) -> set:
        s = re.sub(r"\s+", " ", s.lower().strip())
        if len(s) < n:
            return set()
        return {s[i : i + n] for i in range(len(s) - n + 1)}

    ga, gb = grams(a), grams(b)
    if not ga or not gb:
        return 0.0
    inter = len(ga & gb)
    union = len(ga | gb)
    return inter / union if union else 0.0


def tfidf_cosine_pairs(
    sentences: List[str], corpus: List[str]
) -> Tuple[np.ndarray, TfidfVectorizer]:
    """Cosine similarity of each sentence against concatenated corpus chunks."""
    if not sentences or not corpus:
        return np.zeros((len(sentences), 1)), TfidfVectorizer()
    all_text = sentences + corpus
    vectorizer = TfidfVectorizer(
        max_features=8000,
        ngram_range=(1, 2),
        stop_words="english",
    )
    try:
        X = vectorizer.fit_transform(all_text)
    except ValueError:
        return np.zeros((len(sentences), 1)), vectorizer
    sent_vecs = X[: len(sentences)]
    corp_mat = X[len(sentences) :]
    if corp_mat.shape[0] == 0:
        return np.zeros((len(sentences), 1)), vectorizer
    sims = cosine_similarity(sent_vecs, corp_mat)
    max_per_sent = sims.max(axis=1)
    return np.asarray(max_per_sent).reshape(-1, 1), vectorizer


def _normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _make_search_phrases(text: str, max_phrases: int = 3) -> List[str]:
    """
    Build higher-recall web queries from the document.
    We prefer quoted multi-word phrases (good at finding the exact source page).
    """
    words = _normalize_text(text).split()
    if len(words) < 8:
        return []

    # Evenly sampled windows across the document
    window = 12
    starts = np.linspace(0, max(0, len(words) - window), num=min(max_phrases, 4), dtype=int)
    phrases: List[str] = []
    for st in starts:
        phrase = " ".join(words[int(st) : int(st) + window])
        phrase = phrase.strip()
        if len(phrase) >= 40:
            phrases.append(f"\"{phrase}\"")

    # Also include the first sentence as a phrase, truncated
    sents = segment_sentences(text)
    if sents:
        first = _normalize_text(sents[0])[:160]
        if len(first) >= 40:
            phrases.insert(0, f"\"{first}\"")

    # Deduplicate while preserving order
    out: List[str] = []
    seen = set()
    for p in phrases:
        key = p.lower()
        if key not in seen:
            out.append(p)
            seen.add(key)
    return out[:max_phrases]


def _chunk_text_words(text: str, chunk_words: int = 220, max_chunks: int = 30) -> List[str]:
    words = _normalize_text(text).split()
    if not words:
        return []
    chunks = []
    for i in range(0, len(words), chunk_words):
        c = " ".join(words[i : i + chunk_words])
        if len(c) >= 80:
            chunks.append(c[:9000])
        if len(chunks) >= max_chunks:
            break
    return chunks


def semantic_max_similarity(
    sentences: List[str], reference_text: str
) -> List[float]:
    """Per-sentence max semantic similarity to reference (chunked)."""
    model = _get_sentence_model()
    if model is None or not reference_text.strip():
        return [0.0] * len(sentences)

    ref_chunks = []
    words = reference_text.split()
    step = 200
    for i in range(0, len(words), step):
        ref_chunks.append(" ".join(words[i : i + step])[:8000])
    if not ref_chunks:
        return [0.0] * len(sentences)

    try:
        sent_emb = model.encode(sentences, show_progress_bar=False, batch_size=16)
        ref_emb = model.encode(ref_chunks, show_progress_bar=False, batch_size=8)
        sims = cosine_similarity(sent_emb, ref_emb)
        return [float(sims[i].max()) for i in range(len(sentences))]
    except Exception:
        return [0.0] * len(sentences)


@dataclass
class SentenceMatch:
    index: int
    sentence: str
    web_similarity: float
    semantic_similarity: float
    ngram_score: float
    combined_score: float
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    matched: bool = False


@dataclass
class EngineResult:
    sentences: List[str] = field(default_factory=list)
    matches: List[SentenceMatch] = field(default_factory=list)
    plagiarism_percent: float = 0.0
    web_sources: List[Dict[str, Any]] = field(default_factory=list)
    internal_hits: List[Dict[str, Any]] = field(default_factory=list)
    heatmap: List[float] = field(default_factory=list)


def _combined_score(tfidf_sim: float, sem: float, ngram: float) -> float:
    # Weighted blend: semantics + lexical overlap
    return min(
        1.0,
        0.35 * tfidf_sim + 0.45 * sem + 0.20 * ngram,
    )


def run_web_plagiarism(
    text: str,
    cache_get: Callable[[str], Optional[str]],
    cache_set: Callable[[str, str], None],
    progress_cb: Optional[Callable[[float, str], None]] = None,
    max_sentences_sample: int = 40,
    declared_source_url: Optional[str] = None,
) -> Tuple[List[SentenceMatch], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Higher-recall web plagiarism scan:
    - Optional declared_source_url: user-provided page they copied from (clipboard has no URL)
    - Build quoted phrases from the whole document to discover the exact source URL(s)
    - Fetch candidate pages and score them against the whole document
    - Sample sentences for per-sentence highlighting and map each to best-matching URL
    """
    from web_search import (
        fetch_page_title_and_text,
        get_cached_or_search,
        merge_snippets_for_compare,
    )

    sentences = segment_sentences(text)
    if not sentences:
        return [], [], None

    declared_meta: Optional[Dict[str, Any]] = None
    global_by_url: Dict[str, Dict[str, Any]] = {}

    if declared_source_url:
        u = declared_source_url.strip()
        if progress_cb:
            progress_cb(0.11, "Phase 2/4: Loading declared source page…")
        t_title, page_text = fetch_page_title_and_text(u)
        global_by_url[u] = {
            "url": u,
            "title": t_title or "",
            "snippet": (page_text or "")[:800],
            "page_text": page_text or "",
        }
        ref = (page_text or "").strip()
        sim_doc = 0.0
        if ref:
            chunks = _chunk_text_words(ref, chunk_words=220, max_chunks=22) or [ref[:9000]]
            t_arr, _ = tfidf_cosine_pairs([text[:12000]], chunks)
            tf = float(t_arr[0][0]) if t_arr.size else 0.0
            sem = semantic_max_similarity([text[:12000]], ref[:8000])[0]
            ng = ngram_overlap(text[:8000], ref[:8000], n=5)
            sim_doc = _combined_score(tf, sem, ng)
        note = None
        if not ref:
            note = (
                "Page text could not be loaded (blocked, paywall, or invalid URL). "
                "The link is still stored for your report."
            )
        declared_meta = {
            "url": u,
            "title": t_title or "",
            "document_similarity": round(sim_doc, 4),
            "page_fetched": bool(ref),
            "note": note,
        }

    # --- Step 0: document-level search to find the likely original pages ---
    if progress_cb:
        progress_cb(0.12, "Phase 2/4: Web scan — discovering source pages…")

    global_items: List[Dict[str, Any]] = []
    for qi, q in enumerate(_make_search_phrases(text), start=1):
        if progress_cb:
            progress_cb(0.12 + 0.10 * (qi / 4.0), f"Web scan: search {qi}/3")
        items = get_cached_or_search(q, cache_get, cache_set, max_results=5)
        for it in items or []:
            u = (it.get("url") or "").strip()
            if not u:
                continue
            prev = global_by_url.get(u)
            if prev is None:
                global_by_url[u] = it
            else:
                # keep richer metadata
                if not prev.get("title") and it.get("title"):
                    prev["title"] = it.get("title")
                if not prev.get("snippet") and it.get("snippet"):
                    prev["snippet"] = it.get("snippet")

    global_items = list(global_by_url.values())[:18]

    # Score each candidate page against the full input text (TF-IDF + semantics + ngrams)
    doc_sources: List[Dict[str, Any]] = []
    for it in global_items:
        page = (it.get("page_text") or "").strip()
        # If page fetch failed, still consider snippet (lower confidence)
        ref = page if page else (it.get("snippet") or "")
        is_declared = bool(
            declared_source_url
            and (it.get("url") or "").strip() == declared_source_url.strip()
        )
        if not ref.strip() and not is_declared:
            continue
        if not ref.strip() and is_declared:
            doc_sources.append(
                {
                    "url": it.get("url"),
                    "title": it.get("title") or "",
                    "similarity": 0.0,
                    "_tfidf": 0.0,
                    "_sem": 0.0,
                    "_ng": 0.0,
                    "_page_text": "",
                    "_snippet": (it.get("snippet") or "")[:1200],
                }
            )
            continue
        chunks = _chunk_text_words(ref, chunk_words=220, max_chunks=22) or [ref[:9000]]
        t, _ = tfidf_cosine_pairs([text[:12000]], chunks)
        tf = float(t[0][0]) if t.size else 0.0
        sem = semantic_max_similarity([text[:12000]], ref[:8000])[0]
        ng = ngram_overlap(text[:8000], ref[:8000], n=5)
        comb = _combined_score(tf, sem, ng)
        doc_sources.append(
            {
                "url": it.get("url"),
                "title": it.get("title") or "",
                "similarity": comb,
                "_tfidf": tf,
                "_sem": sem,
                "_ng": ng,
                "_page_text": page[:12000] if page else "",
                "_snippet": (it.get("snippet") or "")[:1200],
            }
        )

    for d in doc_sources:
        if declared_source_url and (d.get("url") or "").strip() == declared_source_url.strip():
            d["similarity"] = min(1.0, float(d.get("similarity", 0.0)) + 0.15)

    doc_sources.sort(key=lambda x: x.get("similarity", 0.0), reverse=True)
    top_doc_sources = doc_sources[:10]

    # Sample evenly if too many
    if len(sentences) > max_sentences_sample:
        idxs = np.linspace(0, len(sentences) - 1, max_sentences_sample, dtype=int)
        sentences = [sentences[i] for i in idxs]

    matches: List[SentenceMatch] = []
    sources_agg: Dict[str, Dict[str, Any]] = {}

    def wrap_cache_get(qh):
        return cache_get(qh)

    def wrap_cache_set(qh, data):
        cache_set(qh, data)

    total = len(sentences)
    for i, sent in enumerate(sentences):
        if progress_cb:
            progress_cb(0.1 + 0.7 * (i / max(total, 1)), f"Web check {i+1}/{total}")

        # Sentence-level query (unquoted) + document-level candidates (quoted phrases)
        # Avoid hammering the search provider: if we already found document-level
        # candidates, rely on them instead of searching every sentence.
        items = []
        if not global_items:
            items = get_cached_or_search(sent[:240], wrap_cache_get, wrap_cache_set, max_results=4)
        # Merge in global items to improve recall for copied-from-web text
        merged_items = (items or []) + global_items
        merged = merge_snippets_for_compare(merged_items)
        corpus = [merged] if merged else [" "]

        tfidf_sims, _ = tfidf_cosine_pairs([sent], corpus)
        tfidf_val = float(tfidf_sims[0][0]) if tfidf_sims.size else 0.0
        sem_vals = semantic_max_similarity([sent], merged)
        sem_val = sem_vals[0] if sem_vals else 0.0
        ng = ngram_overlap(sent, merged)

        best_url = None
        best_title = None
        best_piece = 0.0
        best_comb = 0.0

        # Prefer matching against actual page text from the doc-level candidates
        for src in top_doc_sources:
            piece = (src.get("_page_text") or "")[:6000]
            if not piece.strip():
                piece = (src.get("_snippet") or "")[:1200]
            if not piece.strip():
                continue
            t, _ = tfidf_cosine_pairs([sent], [piece])
            tval = float(t[0][0]) if t.size else 0.0
            sval = semantic_max_similarity([sent], piece)[0]
            ngv = ngram_overlap(sent, piece, n=4)
            c = _combined_score(tval, sval, ngv)
            if c > best_comb:
                best_comb = c
                best_piece = tval
                best_url = src.get("url")
                best_title = src.get("title")

        # Fall back to query-time items if doc-level sources weren't helpful
        if best_url is None:
            for it in items or []:
                piece = (it.get("snippet", "") or "") + " " + (it.get("page_text") or "")[:2500]
                if not piece.strip():
                    continue
                t, _ = tfidf_cosine_pairs([sent], [piece])
                tval = float(t[0][0]) if t.size else 0.0
                sval = semantic_max_similarity([sent], piece)[0]
                ngv = ngram_overlap(sent, piece, n=4)
                c = _combined_score(tval, sval, ngv)
                if c > best_comb:
                    best_comb = c
                    best_piece = tval
                    best_url = it.get("url")
                    best_title = it.get("title")

        comb = _combined_score(tfidf_val, sem_val, ng)
        # More robust: if sentence clearly aligns to a specific page, mark it
        matched = (
            comb >= 0.52
            or tfidf_val >= 0.45
            or sem_val >= 0.72
            or best_comb >= 0.56
            or (best_piece >= 0.48 and ng >= 0.30)
        )

        if declared_source_url and declared_meta and declared_meta.get("page_fetched"):
            u = declared_source_url.strip()
            decl_src = next(
                (s for s in top_doc_sources if (s.get("url") or "").strip() == u),
                None,
            )
            if decl_src:
                piece = (decl_src.get("_page_text") or "")[:6000]
                if not piece.strip():
                    piece = (decl_src.get("_snippet") or "")[:1200]
                if piece.strip():
                    t_d, _ = tfidf_cosine_pairs([sent], [piece])
                    td = float(t_d[0][0]) if t_d.size else 0.0
                    sd = semantic_max_similarity([sent], piece)[0]
                    ngd = ngram_overlap(sent, piece, n=4)
                    c_decl = _combined_score(td, sd, ngd)
                    if c_decl >= max(best_comb - 0.08, 0.42):
                        best_url = u
                        best_title = decl_src.get("title") or declared_meta.get("title")
                        best_comb = max(best_comb, c_decl)
                        if c_decl >= 0.5 or td >= 0.42 or sd >= 0.68:
                            matched = True

        matches.append(
            SentenceMatch(
                index=i,
                sentence=sent,
                web_similarity=tfidf_val,
                semantic_similarity=sem_val,
                ngram_score=ng,
                combined_score=comb,
                source_url=best_url,
                source_title=best_title,
                matched=matched,
            )
        )

        if best_url:
            sources_agg[best_url] = {
                "url": best_url,
                "title": best_title or "",
                "similarity": max(
                    sources_agg.get(best_url, {}).get("similarity", 0), comb
                ),
            }

    # Merge in top document-level sources so the bar chart highlights likely pages
    for s in top_doc_sources[:8]:
        u = s.get("url")
        if not u:
            continue
        prev = sources_agg.get(u)
        if prev is None:
            sources_agg[u] = {"url": u, "title": s.get("title") or "", "similarity": s.get("similarity", 0.0)}
        else:
            prev["similarity"] = max(float(prev.get("similarity", 0.0)), float(s.get("similarity", 0.0)))
            if not prev.get("title") and s.get("title"):
                prev["title"] = s.get("title")

    out_sources = list(sources_agg.values())
    out_sources.sort(key=lambda x: x.get("similarity", 0.0), reverse=True)

    if declared_meta and declared_meta.get("url"):
        u = declared_meta["url"]
        sim = float(declared_meta.get("document_similarity", 0.0))
        prev = next((x for x in out_sources if x.get("url") == u), None)
        if prev is None:
            out_sources.insert(
                0,
                {
                    "url": u,
                    "title": declared_meta.get("title") or "",
                    "similarity": sim,
                },
            )
        else:
            prev["similarity"] = max(float(prev.get("similarity", 0.0)), sim)
            if not prev.get("title") and declared_meta.get("title"):
                prev["title"] = declared_meta["title"]
        out_sources.sort(key=lambda x: x.get("similarity", 0.0), reverse=True)

    return matches, out_sources, declared_meta


def run_internal_matching(
    text: str,
    other_documents: List[Tuple[int, str, str]],
    progress_cb: Optional[Callable[[float, str], None]] = None,
) -> List[Dict[str, Any]]:
    """
    other_documents: list of (doc_id, filename, full_text)
    """
    sentences = segment_sentences(text)
    if not sentences or not other_documents:
        return []

    hits = []
    model = _get_sentence_model()

    for j, (doc_id, fname, otext) in enumerate(other_documents):
        if progress_cb:
            progress_cb(
                0.82 + 0.15 * (j / max(len(other_documents), 1)),
                f"Internal compare: {fname}",
            )
        if not otext or len(otext) < 30:
            continue

        # Chunk other doc
        owords = otext.split()
        chunks = [" ".join(owords[i : i + 250]) for i in range(0, len(owords), 250)]
        chunks = [c for c in chunks if len(c) > 40][:30]

        if model:
            try:
                s_emb = model.encode(sentences[:50], show_progress_bar=False)
                c_emb = model.encode(chunks, show_progress_bar=False)
                sims = cosine_similarity(s_emb, c_emb)
                max_sim = float(sims.max())
            except Exception:
                max_sim = 0.0
        else:
            t, _ = tfidf_cosine_pairs(sentences[:30], chunks)
            max_sim = float(t.max()) if t.size else 0.0

        if max_sim >= 0.55:
            hits.append(
                {
                    "document_id": doc_id,
                    "filename": fname,
                    "similarity": round(max_sim, 4),
                }
            )

    hits.sort(key=lambda x: x["similarity"], reverse=True)
    return hits


def plagiarism_percent_from_matches(matches: List[SentenceMatch]) -> float:
    if not matches:
        return 0.0
    flagged = sum(1 for m in matches if m.matched)
    return round(100.0 * flagged / len(matches), 2)


def build_heatmap(matches: List[SentenceMatch]) -> List[float]:
    return [round(m.combined_score, 4) for m in matches]


def serialize_engine_result(
    matches: List[SentenceMatch],
    web_sources: List[Dict],
    internal_hits: List[Dict],
    ai_probability: float,
    plagiarism_percent: float,
    declared_source: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "plagiarism_percent": plagiarism_percent,
        "ai_probability": ai_probability,
        "sentences": [
            {
                "index": m.index,
                "text": m.sentence,
                "web_similarity": round(m.web_similarity, 4),
                "semantic_similarity": round(m.semantic_similarity, 4),
                "ngram_score": round(m.ngram_score, 4),
                "combined_score": round(m.combined_score, 4),
                "matched": m.matched,
                "source_url": m.source_url,
                "source_title": m.source_title,
            }
            for m in matches
        ],
        "web_sources": web_sources,
        "internal_hits": internal_hits,
        "heatmap": build_heatmap(matches),
    }
    if declared_source is not None:
        payload["declared_source"] = declared_source
    return payload
