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
) -> Tuple[List[SentenceMatch], List[Dict[str, Any]]]:
    """
    Sample sentences (cap for API limits), search each, compare to merged snippets.
    """
    from web_search import get_cached_or_search, merge_snippets_for_compare

    sentences = segment_sentences(text)
    if not sentences:
        return [], []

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

        items = get_cached_or_search(
            sent[:240],
            wrap_cache_get,
            wrap_cache_set,
            max_results=4,
        )
        merged = merge_snippets_for_compare(items)
        corpus = [merged] if merged else [" "]

        tfidf_sims, _ = tfidf_cosine_pairs([sent], corpus)
        tfidf_val = float(tfidf_sims[0][0]) if tfidf_sims.size else 0.0
        sem_vals = semantic_max_similarity([sent], merged)
        sem_val = sem_vals[0] if sem_vals else 0.0
        ng = ngram_overlap(sent, merged)

        best_url = None
        best_title = None
        best_piece = 0.0
        for it in items:
            piece = it.get("snippet", "") + " " + (it.get("page_text") or "")[:2000]
            if not piece.strip():
                continue
            t, _ = tfidf_cosine_pairs([sent], [piece])
            tval = float(t[0][0]) if t.size else 0.0
            if tval > best_piece:
                best_piece = tval
                best_url = it.get("url")
                best_title = it.get("title")

        comb = _combined_score(tfidf_val, sem_val, ng)
        matched = comb >= 0.52 or tfidf_val >= 0.45 or sem_val >= 0.72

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

    return matches, list(sources_agg.values())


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
) -> Dict[str, Any]:
    return {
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
