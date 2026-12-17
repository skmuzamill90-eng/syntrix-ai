"""Embedding Generation Service using Sentence Transformers (with deterministic fallback)."""
import hashlib
import logging
import re
import threading
from time import perf_counter
from typing import List

import numpy as np

from app.core.config import settings

try:
    from sentence_transformers import SentenceTransformer
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    HAS_SENTENCE_TRANSFORMERS = False

EMBEDDING_DIM = 384
_MODEL_INSTANCE = None
_MODEL_LOCK = threading.Lock()
logger = logging.getLogger(__name__)


def _get_model():
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None and HAS_SENTENCE_TRANSFORMERS:
        with _MODEL_LOCK:
            if _MODEL_INSTANCE is None:
                _MODEL_INSTANCE = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _MODEL_INSTANCE


def initialize_embedding_model():
    """Load the configured model once during application startup."""
    started = perf_counter()
    model = _get_model()
    if model is None:
        logger.info("Sentence Transformers unavailable; using the deterministic local embedding fallback.")
    else:
        logger.info(
            "Embedding model initialized model=%s duration_ms=%.2f",
            settings.EMBEDDING_MODEL,
            (perf_counter() - started) * 1000,
        )


def _fallback_embed_text(text: str, dim: int = EMBEDDING_DIM) -> np.ndarray:
    """Deterministic L2-normalized hashed unigram+bigram embedding for offline/test environments."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower())
    if not tokens:
        return vec
    features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    for feat in features:
        h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec


def embed_texts(texts: List[str], batch_size: int = 16) -> np.ndarray:
    """Return float32 L2-normalized matrix of shape (len(texts), dim)."""
    if not texts:
        return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)

    model = _get_model()
    if model is not None:
        arr = model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(arr, dtype=np.float32)

    return np.vstack([_fallback_embed_text(t) for t in texts]).astype(np.float32)


def embed_query(query: str) -> np.ndarray:
    return embed_texts([query])[0]
