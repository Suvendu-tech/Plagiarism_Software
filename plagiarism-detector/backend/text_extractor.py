"""
Extract plain text from PDF (pdfminer), DOCX (python-docx), and TXT.
Optional spaCy for sentence segmentation; falls back to NLTK or regex.
"""
import re
from io import BytesIO
from typing import List, Optional

from pdfminer.high_level import extract_text as pdfminer_extract
from pdfminer.pdfparser import PDFSyntaxError
from docx import Document as DocxDocument
import PyPDF2


_spacy_nlp = None


def _get_spacy():
    global _spacy_nlp
    if _spacy_nlp is None:
        try:
            import spacy
            _spacy_nlp = spacy.load("en_core_web_sm")
        except OSError:
            _spacy_nlp = False  # type: ignore
    return _spacy_nlp if _spacy_nlp else None


def extract_from_pdf(data: bytes) -> str:
    """Primary: pdfminer; fallback: PyPDF2."""
    try:
        text = pdfminer_extract(BytesIO(data)) or ""
        if text.strip():
            return _normalize_whitespace(text)
    except (PDFSyntaxError, Exception):
        pass
    reader = PyPDF2.PdfReader(BytesIO(data))
    parts = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    return _normalize_whitespace("\n".join(parts))


def extract_from_docx(data: bytes) -> str:
    doc = DocxDocument(BytesIO(data))
    paras = [p.text for p in doc.paragraphs if p.text.strip()]
    return _normalize_whitespace("\n".join(paras))


def extract_from_txt(data: bytes) -> str:
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            return _normalize_whitespace(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return _normalize_whitespace(data.decode("utf-8", errors="replace"))


def extract_text(filename: str, data: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return extract_from_pdf(data)
    if lower.endswith(".docx"):
        return extract_from_docx(data)
    if lower.endswith(".txt"):
        return extract_from_txt(data)
    raise ValueError(f"Unsupported file type: {filename}")


def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def segment_sentences(text: str) -> List[str]:
    """
    Automatic sentence segmentation: spaCy if available, else NLTK, else regex.
    Filters very short fragments.
    """
    text = text.strip()
    if not text:
        return []

    nlp = _get_spacy()
    if nlp:
        doc = nlp(text)
        return [s.text.strip() for s in doc.sents if len(s.text.strip()) > 15]

    try:
        import nltk
        try:
            nltk.data.find("tokenizers/punkt")
        except LookupError:
            nltk.download("punkt", quiet=True)
        from nltk.tokenize import sent_tokenize
        sents = sent_tokenize(text)
        return [s.strip() for s in sents if len(s.strip()) > 15]
    except Exception:
        pass

    # Regex fallback
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if len(p.strip()) > 15]


def preview_text(text: str, max_chars: int = 2000) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."
