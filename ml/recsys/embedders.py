"""Text embedders for the semantic component (design §7.4a, §7.10).

All embedders return float32 row vectors with unit length, so a dot product is cosine similarity.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Protocol, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

log = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str

    def encode(self, texts: Sequence[str]) -> np.ndarray: ...


class MiniLMEmbedder:
    """sentence-transformers all-MiniLM-L6-v2 on CPU (384 dimensions)."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", cache_folder: str | None = None):
        from sentence_transformers import SentenceTransformer  # imported here: heavy import

        self.name = "minilm"
        self.model_name = model_name
        self._model = SentenceTransformer(model_name, device="cpu", cache_folder=cache_folder)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        vecs = self._model.encode(
            list(texts), batch_size=64, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return vecs.astype(np.float32)


class TfidfEmbedder:
    """TF-IDF vectors fitted on a corpus of internship texts.

    Used as the TF-IDF baseline model and as the fallback if the embedding model is unavailable (NFR-19).
    """

    def __init__(self, corpus: Sequence[str], max_features: int = 5000):
        self.name = "tfidf"
        self._vec = TfidfVectorizer(
            lowercase=True, stop_words="english", ngram_range=(1, 2), sublinear_tf=True,
            max_features=max_features, token_pattern=r"(?u)\b[\w+#.]+\b",
        )
        self._vec.fit(list(corpus))

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        return self._vec.transform(list(texts)).toarray().astype(np.float32)  # rows already L2-normalised


class CachedEmbedder:
    """Wraps an embedder with an on-disk cache keyed by SHA-256 of model name and text (used by evaluation)."""

    def __init__(self, inner: Embedder, cache_path: str | Path):
        self.inner = inner
        self.name = inner.name
        self.path = Path(cache_path)
        self._cache: dict[str, np.ndarray] = {}
        self._dirty = False
        if self.path.exists():
            data = np.load(self.path)
            self._cache = {k: data[k] for k in data.files}

    def flush(self) -> None:
        """Write new vectors to disk (call once at the end, not on every miss)."""
        if self._dirty:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(self.path, **self._cache)
            self._dirty = False

    def _key(self, text: str) -> str:
        model = getattr(self.inner, "model_name", self.inner.name)  # another model must never reuse a vector
        return hashlib.sha256(f"{model}\n{text}".encode()).hexdigest()

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        keys = [self._key(t) for t in texts]
        missing = sorted({k: t for k, t in zip(keys, texts) if k not in self._cache}.items())
        if missing:
            vecs = self.inner.encode([t for _, t in missing])
            for (k, _), v in zip(missing, vecs):
                self._cache[k] = v
            self._dirty = True
        return np.stack([self._cache[k] for k in keys]) if keys else np.zeros((0, 0), np.float32)


def load_embedder(model_name: str, fallback_corpus: Sequence[str]) -> Embedder:
    """MiniLM if it can be loaded; otherwise TF-IDF, with a warning (NFR-19)."""
    try:
        return MiniLMEmbedder(model_name)
    except Exception as exc:  # missing files, no network on first run, corrupt cache ...
        log.warning("embedding model unavailable (%s); falling back to TF-IDF", exc)
        return TfidfEmbedder(fallback_corpus)
