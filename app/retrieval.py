import math
import re
from collections import Counter
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

from app.ai import client
from app.config import settings
from app.pgvector_store import search_documents

credential = DefaultAzureCredential()

search_client = SearchClient(
    endpoint=settings.search_endpoint,
    index_name=settings.search_index,
    credential=credential,
) if settings.search_endpoint and settings.search_index else None


def retrieve_local(question: str, limit: int) -> list[dict]:
    """Rank local text passages by their shared, informative words."""
    words = lambda text: re.findall(r"[a-z0-9]+", text.lower())
    stop = {"a", "an", "and", "are", "for", "how", "i", "in", "is", "my", "of", "on", "the", "to", "what", "when", "where"}
    query = set(words(question)) - stop
    passages = []
    for path in sorted((Path(__file__).resolve().parent.parent / "data").glob("*.txt")):
        for paragraph in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")):
            paragraph = paragraph.strip()
            if paragraph:
                passages.append((path, paragraph, Counter(words(paragraph))))
    results = []
    for path, paragraph, counts in passages:
        score = sum((1 + math.log(counts[word])) * math.log(1 + len(passages) / (1 + sum(word in p[2] for p in passages))) for word in query if counts[word])
        if score:
            results.append({"title": paragraph.splitlines()[0][:100], "content": paragraph, "source": path.name, "score": score})
    return sorted(results, key=lambda item: item["score"], reverse=True)[:limit]


def retrieve(question: str, limit: int = 3) -> list[dict]:
    if settings.retrieval_backend == "local":
        return retrieve_local(question, limit)
    if settings.retrieval_backend not in {
        "azure_search",
        "pgvector",
    }:
        raise RuntimeError(
            "RETRIEVAL_BACKEND must be "
            "'azure_search', 'pgvector', or 'local'"
        )

    embedding = client.embeddings.create(
        model=settings.embedding_deployment,
        input=question,
    ).data[0].embedding

    if settings.retrieval_backend == "pgvector":
        return search_documents(embedding, limit)

    vector_query = VectorizedQuery(
        vector=embedding,
        k_nearest_neighbors=limit,
        fields="content_vector",
    )

    results = search_client.search(
        search_text=question,
        vector_queries=[vector_query],
        select=["title", "content", "source"],
        top=limit,
    )

    return [
        {
            "title": result["title"],
            "content": result["content"],
            "source": result["source"],
            "score": result["@search.score"],
        }
        for result in results
    ]
