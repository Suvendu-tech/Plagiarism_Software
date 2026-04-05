"""
End-to-end plagiarism pipeline: AI score, web match, internal DB match.
Used by Flask background threads and optional Celery workers.
"""
import json
from typing import Callable, Optional

from database import db, Document, JobStatus, PlagiarismReport, SearchCache
from ai_detector import detect_ai_assistant_hints, predict_ai_probability
from plagiarism_engine import (
    run_web_plagiarism,
    run_internal_matching,
    plagiarism_percent_from_matches,
    serialize_engine_result,
)


def _cache_get(qh: str) -> Optional[str]:
    row = SearchCache.query.filter_by(query_hash=qh).first()
    return row.result_json if row else None


def _cache_set(qh: str, data: str) -> None:
    row = SearchCache.query.filter_by(query_hash=qh).first()
    if row:
        row.result_json = data
    else:
        db.session.add(SearchCache(query_hash=qh, result_json=data))
    db.session.commit()


def run_plagiarism_pipeline(
    document_id: int,
    job_id: str,
    progress_cb: Optional[Callable[[float, str], None]] = None,
) -> Optional[int]:
    """
    Runs full analysis; updates JobStatus; returns new PlagiarismReport.id or None.
    """
    job = JobStatus.query.get(job_id)
    doc = Document.query.get(document_id)
    if not doc or not doc.extracted_text:
        if job:
            job.status = "error"
            job.error = "Document not found or empty text"
            db.session.commit()
        return None

    def progress(p: float, msg: str):
        if progress_cb:
            progress_cb(p, msg)
        if job:
            job.progress = min(1.0, max(0.0, p))
            job.message = msg
            db.session.commit()

    text = doc.extracted_text

    progress(0.05, "Phase 1/4: AI-generated text detection…")
    ai = predict_ai_probability(text)
    ai_p = float(ai.get("ai_probability", 0))

    progress(0.1, "Phase 2/4: Web plagiarism scan (TF-IDF, semantic, n-grams)…")
    declared_url = (getattr(doc, "source_url", None) or "").strip() or None
    matches, web_sources, declared_meta = run_web_plagiarism(
        text,
        _cache_get,
        _cache_set,
        progress_cb=progress,
        declared_source_url=declared_url,
    )

    progress(0.8, "Phase 3/4: Internal document database matching…")
    others = Document.query.filter(
        Document.id != doc.id,
        Document.extracted_text.isnot(None),
    ).all()
    internal_payload = [(d.id, d.filename, d.extracted_text or "") for d in others]
    internal_hits = run_internal_matching(text, internal_payload, progress_cb=progress)

    pct = plagiarism_percent_from_matches(matches)
    if internal_hits:
        boost = min(15.0, max(h["similarity"] for h in internal_hits) * 10)
        pct = min(100.0, pct + boost)

    progress(0.95, "Phase 4/4: Finalizing report…")

    result = serialize_engine_result(
        matches, web_sources, internal_hits, ai_p, pct, declared_source=declared_meta
    )
    result["ai_method"] = ai.get("method")
    result["ai_assistant_hints"] = detect_ai_assistant_hints(text)

    report = PlagiarismReport(
        document_id=doc.id,
        result_json=json.dumps(result),
        plagiarism_percent=pct,
        ai_probability=ai_p,
    )
    db.session.add(report)
    db.session.flush()

    if job:
        job.status = "done"
        job.progress = 1.0
        job.message = "Complete — report ready"
        job.report_id = report.id
    db.session.commit()
    return report.id
