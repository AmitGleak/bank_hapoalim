"""Sentence-transformers embeddings, following ElasticSearch_Python_Tutorial/16_embeddings.

The model is loaded once (lazily) and moved to CUDA when available. Encoding is
CPU/GPU-bound and synchronous, so async callers run it in a thread.
"""

import logging
import threading

import torch
from fastapi.concurrency import run_in_threadpool
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

log = logging.getLogger(__name__)

_model: SentenceTransformer | None = None
_lock = threading.Lock()


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                name = get_settings().embedding_model
                device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
                model = SentenceTransformer(name)
                model = model.to(device)
                log.info(
                    "Embedding model %s on %s (dims=%d, max_seq_length=%d)",
                    name,
                    device,
                    model.get_embedding_dimension(),
                    model.max_seq_length,
                )
                _model = model
    return _model


def embedding_dims() -> int:
    return int(get_model().get_embedding_dimension())


def embed(texts: list[str]) -> list[list[float]]:
    vectors = get_model().encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    return [v.tolist() for v in vectors]


async def embed_async(texts: list[str]) -> list[list[float]]:
    return await run_in_threadpool(embed, texts)
