"""Elasticsearch index for policy chunks, plus the (re)index CLI.

    uv run python -m app.policies.index

Recreates the index from the Markdown files in `policies/`. Chunk IDs are
deterministic (`DEP-POLICY-v3-c2`), so re-running always yields the same index.
"""

import asyncio
import logging
from functools import lru_cache

from elasticsearch import AsyncElasticsearch
from elasticsearch.helpers import async_bulk

from app.core.config import get_settings
from app.policies.documents import PolicyChunk, chunk_document, load_policies
from app.policies.embeddings import embed_async, embedding_dims

log = logging.getLogger(__name__)


@lru_cache
def get_es() -> AsyncElasticsearch:
    return AsyncElasticsearch(get_settings().elasticsearch_url, request_timeout=30)


def index_mappings(dims: int) -> dict:
    return {
        "properties": {
            "doc_id": {"type": "keyword"},
            "version": {"type": "integer"},
            "ref": {"type": "keyword"},
            "title": {"type": "text"},
            "status": {"type": "keyword"},
            "allowed_roles": {"type": "keyword"},
            "effective_from": {"type": "date"},
            "effective_to": {"type": "date"},
            "superseded_by": {"type": "keyword"},
            "chunk_index": {"type": "integer"},
            "sections": {"type": "integer"},
            "section_titles": {"type": "text"},
            "text": {"type": "text"},
            "embedding": {
                "type": "dense_vector",
                "dims": dims,
                "index": True,
                "similarity": "cosine",
                # explicit: ES 9 would otherwise pick binary quantization (bbq) at 384 dims
                "index_options": {"type": "int8_hnsw"},
            },
        }
    }


def chunk_source(chunk: PolicyChunk, vector: list[float]) -> dict:
    doc = chunk.doc
    return {
        "doc_id": doc.doc_id,
        "version": doc.version,
        "ref": doc.ref,
        "title": doc.title,
        "status": doc.status,
        "allowed_roles": doc.allowed_roles,
        "effective_from": doc.effective_from.isoformat(),
        "effective_to": doc.effective_to.isoformat() if doc.effective_to else None,
        "superseded_by": doc.superseded_by,
        "chunk_index": chunk.chunk_index,
        "sections": chunk.sections,
        "section_titles": chunk.section_titles,
        "text": chunk.text,
        "embedding": vector,
    }


async def reindex(es: AsyncElasticsearch | None = None, index: str | None = None) -> dict[str, int]:
    """Drop and rebuild the policy index. Returns chunk counts per document."""
    settings = get_settings()
    es = es or get_es()
    index = index or settings.policy_index

    docs = load_policies(settings.policies_dir)
    chunks = [
        c for d in docs for c in chunk_document(d, settings.policy_chunk_size, settings.policy_chunk_overlap)
    ]
    vectors = await embed_async([c.embedding_text for c in chunks])

    await es.indices.delete(index=index, ignore_unavailable=True)
    await es.indices.create(index=index, mappings=index_mappings(embedding_dims()))
    await async_bulk(
        es,
        ({"_index": index, "_id": c.chunk_id, "_source": chunk_source(c, v)} for c, v in zip(chunks, vectors)),
        refresh="wait_for",
    )
    counts: dict[str, int] = {}
    for c in chunks:
        counts[c.doc.ref] = counts.get(c.doc.ref, 0) + 1
    log.info("Indexed %d chunks into %s: %s", len(chunks), index, counts)
    return counts


async def index_status(es: AsyncElasticsearch | None = None) -> int | None:
    """Number of indexed chunks, or None when the index does not exist."""
    es = es or get_es()
    index = get_settings().policy_index
    if not await es.indices.exists(index=index):
        return None
    return int((await es.count(index=index))["count"])


async def _main() -> None:
    settings = get_settings()
    print(f"Indexing {settings.policies_dir} into {settings.elasticsearch_url}/{settings.policy_index}")
    print(f"chunk_size={settings.policy_chunk_size} overlap={settings.policy_chunk_overlap}")
    try:
        counts = await reindex()
    finally:
        await get_es().close()
    for ref, n in counts.items():
        print(f"  {ref}: {n} chunks")
    print(f"Done: {sum(counts.values())} chunks")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    asyncio.run(_main())
