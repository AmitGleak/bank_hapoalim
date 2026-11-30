"""Policy retrieval: permission-filtered hybrid search in Elasticsearch.

- Permissions are enforced INSIDE the Elasticsearch query (allowed_roles filter), so
  text the user may not see never leaves Elasticsearch and never reaches the LLM.
- By default only the active, currently effective version is searched; archived
  versions are included only on request (history questions).
- Relevance gate: a `knn` query with a minimum cosine similarity is required (`must`);
  a BM25 `match` only adds to the score of chunks that already passed the gate. When
  nothing passes, the result is empty and the answer must say "not in the policies".
"""

from datetime import date

from elasticsearch import AsyncElasticsearch

from app.core.config import get_settings
from app.policies.embeddings import embed_async
from app.policies.index import get_es
from app.policies.schemas import PolicyHit

BM25_BOOST = 0.1  # BM25 scores are unbounded; keep them a tie-breaker next to cosine (0..1)


def build_filters(role: str, include_archived: bool, today: date) -> list[dict]:
    filters: list[dict] = [{"term": {"allowed_roles": role}}]
    if not include_archived:
        filters += [
            {"term": {"status": "ACTIVE"}},
            {"range": {"effective_from": {"lte": today.isoformat()}}},
            {
                "bool": {
                    "should": [
                        {"bool": {"must_not": {"exists": {"field": "effective_to"}}}},
                        {"range": {"effective_to": {"gte": today.isoformat()}}},
                    ],
                    "minimum_should_match": 1,
                }
            },
        ]
    return filters


def build_query(vector: list[float], text: str, filters: list[dict], k: int, min_similarity: float) -> dict:
    return {
        "bool": {
            "must": [
                {
                    "knn": {
                        "field": "embedding",
                        "query_vector": vector,
                        "k": k,
                        "num_candidates": 50,
                        "similarity": min_similarity,
                        "filter": filters,
                    }
                }
            ],
            "should": [{"match": {"text": {"query": text, "boost": BM25_BOOST}}}],
            "filter": filters,
        }
    }


async def search_policies(
    query: str,
    role: str,
    *,
    include_archived: bool = False,
    k: int | None = None,
    today: date | None = None,
    es: AsyncElasticsearch | None = None,
    index: str | None = None,
) -> list[PolicyHit]:
    settings = get_settings()
    query = query.strip()
    if not query:
        return []
    k = k or settings.policy_search_k
    filters = build_filters(role, include_archived, today or date.today())
    [vector] = await embed_async([query])
    response = await (es or get_es()).search(
        index=index or settings.policy_index,
        query=build_query(vector, query, filters, k, settings.policy_min_similarity),
        size=k,
        source_excludes=["embedding"],
    )
    return [
        PolicyHit(chunk_id=hit["_id"], score=hit["_score"], **{f: hit["_source"].get(f) for f in _FIELDS})
        for hit in response["hits"]["hits"]
    ]


_FIELDS = (
    "doc_id",
    "version",
    "ref",
    "title",
    "status",
    "sections",
    "section_titles",
    "effective_from",
    "effective_to",
    "superseded_by",
    "text",
)
