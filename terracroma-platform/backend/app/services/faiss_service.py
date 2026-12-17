"""Persistent FAISS Vector Store with incremental add, search, and document-level deletion."""
import json
import os
from pathlib import Path
import threading
from typing import Any, Dict, List, Tuple
import uuid

import numpy as np

from app.core.config import settings
from app.services.embedding_service import EMBEDDING_DIM

try:
    import faiss
    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False


class FaissVectorStore:
    def __init__(self, index_dir: Path | None = None):
        self.index_dir = index_dir or settings.FAISS_INDEX_DIR
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.index_dir / "syntrix.faiss"
        self.numpy_file = self.index_dir / "syntrix_vectors.npy"
        self.meta_file = self.index_dir / "chunk_id_map.json"
        self.metadata: List[Dict[str, Any]] = []
        self._vectors: np.ndarray = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        self._index = None
        self._lock = threading.RLock()
        self.load()

    def load(self):
        with self._lock:
            if self.meta_file.exists():
                self.metadata = json.loads(self.meta_file.read_text(encoding="utf-8"))
            else:
                self.metadata = []

            if HAS_FAISS and self.index_file.exists():
                self._index = faiss.read_index(str(self.index_file))
            elif HAS_FAISS:
                self._index = faiss.IndexFlatIP(EMBEDDING_DIM)

            if self.numpy_file.exists():
                self._vectors = np.load(str(self.numpy_file))
            else:
                self._vectors = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)

    def save(self):
        with self._lock:
            suffix = uuid.uuid4().hex
            metadata_tmp = self.meta_file.with_name(f"{self.meta_file.name}.{suffix}.tmp")
            vectors_tmp = self.numpy_file.with_name(f"{self.numpy_file.name}.{suffix}.tmp")
            index_tmp = self.index_file.with_name(f"{self.index_file.name}.{suffix}.tmp")
            try:
                metadata_tmp.write_text(json.dumps(self.metadata, indent=2), encoding="utf-8")
                with vectors_tmp.open("wb") as stream:
                    np.save(stream, self._vectors)
                if HAS_FAISS and self._index is not None:
                    faiss.write_index(self._index, str(index_tmp))
                os.replace(metadata_tmp, self.meta_file)
                os.replace(vectors_tmp, self.numpy_file)
                if HAS_FAISS and self._index is not None:
                    os.replace(index_tmp, self.index_file)
            finally:
                metadata_tmp.unlink(missing_ok=True)
                vectors_tmp.unlink(missing_ok=True)
                index_tmp.unlink(missing_ok=True)

    def add_chunks(self, vectors: np.ndarray, chunk_metas: List[Dict[str, Any]]) -> List[int]:
        with self._lock:
            return self._add_chunks(vectors, chunk_metas)

    def _add_chunks(self, vectors: np.ndarray, chunk_metas: List[Dict[str, Any]]) -> List[int]:
        if len(chunk_metas) == 0:
            return []
        vecs = np.asarray(vectors, dtype=np.float32)
        start_id = len(self.metadata)
        assigned_ids: List[int] = []
        for i, meta in enumerate(chunk_metas):
            vid = start_id + i
            assigned_ids.append(vid)
            self.metadata.append(
                {
                    "faiss_vector_id": vid,
                    "chunk_uid": meta["chunk_uid"],
                    "document_id": meta["document_id"],
                    "mine_name": meta.get("mine_name"),
                    "financial_year": meta.get("financial_year"),
                    "category": meta.get("category"),
                }
            )
        if self._vectors.shape[0] == 0:
            self._vectors = vecs
        else:
            self._vectors = np.vstack([self._vectors, vecs])

        if HAS_FAISS:
            if self._index is None:
                self._index = faiss.IndexFlatIP(vecs.shape[1])
            self._index.add(vecs)

        self.save()
        return assigned_ids

    def delete_document(self, document_id: int):
        with self._lock:
            self._delete_document(document_id)

    def _delete_document(self, document_id: int):
        """Remove all vectors belonging to document_id and rebuild index cleanly."""
        keep_indices = [i for i, m in enumerate(self.metadata) if m.get("document_id") != document_id]
        if len(keep_indices) == len(self.metadata):
            return
        if not keep_indices:
            self.metadata = []
            self._vectors = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
            if HAS_FAISS:
                self._index = faiss.IndexFlatIP(EMBEDDING_DIM)
        else:
            self._vectors = self._vectors[keep_indices]
            new_meta = []
            for new_vid, old_idx in enumerate(keep_indices):
                item = dict(self.metadata[old_idx])
                item["faiss_vector_id"] = new_vid
                new_meta.append(item)
            self.metadata = new_meta
            if HAS_FAISS:
                self._index = faiss.IndexFlatIP(self._vectors.shape[1])
                self._index.add(self._vectors)
        self.save()

    def search(self, query_vec: np.ndarray, top_k: int = 10) -> List[Tuple[str, float]]:
        with self._lock:
            return self._search(query_vec, top_k)

    def _search(self, query_vec: np.ndarray, top_k: int = 10) -> List[Tuple[str, float]]:
        """Return list of (chunk_uid, similarity_score)."""
        if len(self.metadata) == 0:
            return []
        q = np.asarray(query_vec, dtype=np.float32).reshape(1, -1)
        k = min(top_k, len(self.metadata))

        if HAS_FAISS and self._index is not None and self._index.ntotal > 0:
            scores, indices = self._index.search(q, k)
            results: List[Tuple[str, float]] = []
            for score, idx in zip(scores[0], indices[0]):
                if 0 <= idx < len(self.metadata):
                    results.append((self.metadata[idx]["chunk_uid"], float(score)))
            return results

        if self._vectors.shape[0] == 0:
            return []
        sims = (self._vectors @ q.T).reshape(-1)
        top_idx = np.argsort(-sims)[:k]
        return [(self.metadata[int(i)]["chunk_uid"], float(sims[int(i)])) for i in top_idx]


vector_store = FaissVectorStore()
