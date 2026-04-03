"""
AI-generated text detection using a HuggingFace sequence classifier when available.
Falls back to lightweight lexical/statistical heuristics if the model cannot load.
"""
import math
import re
from collections import Counter
from typing import Dict, Tuple

_model = None
_tokenizer = None


def _heuristic_ai_score(text: str) -> float:
    """
    Proxy score 0..1 when no neural model: low burstiness + uniform word lengths
    can correlate with templated/AI text (not definitive).
    """
    if not text or len(text) < 80:
        return 0.35

    words = re.findall(r"\b[a-zA-Z]{2,}\b", text.lower())
    if len(words) < 20:
        return 0.4

    counts = Counter(words)
    total = len(words)
    freqs = [c / total for c in counts.values()]
    entropy = -sum(p * math.log(p + 1e-12) for p in freqs)

    # Normalize entropy roughly to 0..1 scale (English often ~8-10 bits)
    norm_ent = min(1.0, max(0.0, entropy / 10.0))

    lens = [len(w) for w in words]
    avg_len = sum(lens) / len(lens)
    var = sum((l - avg_len) ** 2 for l in lens) / len(lens)
    # Low variance in word length → slightly more "machine-like"
    len_penalty = 1.0 / (1.0 + var ** 0.5 / 5.0)

    # Higher heuristic → we map to "AI-like" probability
    score = 0.25 + 0.35 * (1.0 - norm_ent) + 0.25 * len_penalty
    return float(min(0.95, max(0.05, score)))


def _load_classifier():
    global _model, _tokenizer
    if _model is not None:
        return _model, _tokenizer
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        # Community model for ChatGPT-like vs human (binary); may download on first run
        model_name = "Hello-SimpleAI/chatgpt-detector-roberta"
        _tokenizer = AutoTokenizer.from_pretrained(model_name)
        _model = AutoModelForSequenceClassification.from_pretrained(model_name)
        _model.eval()
        return _model, _tokenizer
    except Exception:
        _model = False  # type: ignore
        _tokenizer = False  # type: ignore
        return None, None


def predict_ai_probability(text: str) -> Dict[str, float]:
    """
    Returns ai_probability in [0,1] (higher = more likely AI-generated)
    and optional raw logits in debug.
    """
    text = text.strip()
    if len(text) < 50:
        h = _heuristic_ai_score(text)
        return {"ai_probability": h, "method": "heuristic_short"}

    model, tokenizer = _load_classifier()
    if model is None or tokenizer is None:
        h = _heuristic_ai_score(text)
        return {"ai_probability": h, "method": "heuristic_fallback"}

    try:
        import torch

        # Chunk long texts: average probabilities across chunks
        max_len = 512
        chunks = []
        words = text.split()
        step = 400
        for i in range(0, len(words), step):
            chunk = " ".join(words[i : i + step])
            if len(chunk) < 40:
                continue
            chunks.append(chunk[:8000])
        if not chunks:
            chunks = [text[:8000]]

        probs = []
        with torch.no_grad():
            for ch in chunks[:12]:  # cap for latency
                inputs = tokenizer(
                    ch,
                    return_tensors="pt",
                    truncation=True,
                    max_length=max_len,
                    padding=True,
                )
                logits = model(**inputs).logits
                p = torch.softmax(logits, dim=-1)[0]
                # Label 1 = Fake (AI) for this model per HF card
                ai_p = float(p[1].item()) if p.shape[0] > 1 else float(p[0].item())
                probs.append(ai_p)

        avg = sum(probs) / len(probs) if probs else 0.5
        return {"ai_probability": min(0.99, max(0.01, avg)), "method": "roberta_detector"}
    except Exception:
        h = _heuristic_ai_score(text)
        return {"ai_probability": h, "method": "heuristic_error"}
