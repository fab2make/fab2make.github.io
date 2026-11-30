"""OpenAI + pgvector helpers shared by the papers and chat apps.

Every OpenAI call goes through this module so it can be metered: each function
checks the daily budget first (aiquota.limits.ensure_budget) and records the
tokens and estimated cost afterwards.
"""

import logging
from functools import lru_cache

import openai
from django.conf import settings
from pgvector.django import CosineDistance

from aiquota.limits import AILimitReached, ensure_budget, record_response_usage

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_client() -> openai.OpenAI:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    return openai.OpenAI(api_key=settings.OPENAI_API_KEY)


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    return (settings.PROMPTS_DIR / name).read_text(encoding="utf-8")


def complete(prompt: str, model: str | None = None) -> str:
    """Single-turn text completion via the Responses API."""
    model = model or settings.OPENAI_MODEL_FAST
    ensure_budget()
    response = get_client().responses.create(
        model=model,
        input=[{"role": "user", "content": [{"type": "input_text", "text": prompt}]}],
    )
    record_response_usage(model, response.usage)
    return response.output_text.strip()


def stream_text(api_input: list, model: str):
    """Start a streamed Responses API call; returns an iterator of text deltas.

    The budget is checked before the call starts, and usage is recorded when the
    stream reports `response.completed`.
    """
    ensure_budget()
    stream = get_client().responses.create(model=model, input=api_input, stream=True)

    def deltas():
        for event in stream:
            kind = getattr(event, "type", "")
            if kind == "response.output_text.delta":
                yield event.delta
            elif kind == "response.completed":
                record_response_usage(model, getattr(event.response, "usage", None))

    return deltas()


def rewrite_query(user_query: str) -> str:
    prompt = load_prompt("query_rewrite_prompt.txt").format(user_query=user_query)
    try:
        rewritten = complete(prompt, settings.OPENAI_MODEL_FAST)
        logger.info("Query rewritten: %r -> %r", user_query[:80], rewritten[:120])
        return rewritten or user_query
    except AILimitReached:
        raise
    except Exception:  # rewriting is an optimisation; never fail the search on it
        logger.exception("Query rewrite failed; using the raw query.")
        return user_query


def embed_texts(texts: list[str]) -> list[list[float]]:
    ensure_budget()
    model = settings.OPENAI_EMBEDDING_MODEL
    response = get_client().embeddings.create(input=texts, model=model)
    record_response_usage(model, response.usage)
    return [item.embedding for item in response.data]


def vector_search_paper_ids(query: str, papers=None, max_papers: int = 25, max_chunks: int = 60,
                            rewrite: bool = True) -> list[str]:
    """Semantic search: return paper IDs ordered by their best-matching chunk.

    `papers` optionally restricts the search to a Paper queryset (used for filters).
    """
    from .models import PaperChunk  # avoid import cycle at module load

    search_text = rewrite_query(query) if rewrite else query
    query_vector = embed_texts([search_text])[0]

    chunks = PaperChunk.objects.all()
    if papers is not None:
        chunks = chunks.filter(paper__in=papers)
    nearest = (
        chunks.annotate(distance=CosineDistance("embedding", query_vector))
        .order_by("distance")
        .values_list("paper_id", flat=True)[:max_chunks]
    )

    ordered: list[str] = []
    for paper_id in nearest:
        if paper_id not in ordered:
            ordered.append(paper_id)
        if len(ordered) >= max_papers:
            break
    return ordered
