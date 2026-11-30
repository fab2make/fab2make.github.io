"""
Chunks + embeddings, stored with each paper in the data repo:

  chunks.json      {"chunking_version", "chunks": [{position, chunk_type, content}],
                    "embedding": null | {"model", "dimensions", "file", "content_sha256"}}
  embeddings.npy   float32 array [len(chunks), dimensions]; row i embeds chunks[i]

Keeping embeddings in git means the database can be rebuilt at any time
without OpenAI calls, and the dataset ships ready for semantic search.
`content_sha256` records which chunk texts were embedded, so stale embeddings
(after paper.json changes) are detected.
"""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .chunking import build_chunks
from .config import EMBEDDING_DIMENSIONS, OPENAI_EMBEDDING_MODEL
from .record import read_record

CHUNKING_VERSION = "1"
EMBED_BATCH = 96


def chunks_sha256(contents: list[str]) -> str:
    return hashlib.sha256(json.dumps(contents, ensure_ascii=False).encode()).hexdigest()


def status(folder: Path) -> str:
    """'ok' | 'missing' | 'stale' for a paper folder's embeddings."""
    chunks_file, npy = folder / "chunks.json", folder / "embeddings.npy"
    if not chunks_file.exists():
        return "missing"
    meta = json.loads(chunks_file.read_text(encoding="utf-8"))
    emb = meta.get("embedding")
    if not emb or not npy.exists():
        return "missing"
    current = [c.content for c in build_chunks(read_record(folder))]
    if (
        meta.get("chunking_version") != CHUNKING_VERSION
        or emb.get("content_sha256") != chunks_sha256(current)
        or emb.get("model") != OPENAI_EMBEDDING_MODEL
    ):
        return "stale"
    return "ok"


def _embed(texts: list[str]) -> np.ndarray:
    from .llm import client

    vectors = []
    for start in range(0, len(texts), EMBED_BATCH):
        resp = client().embeddings.create(input=texts[start : start + EMBED_BATCH], model=OPENAI_EMBEDDING_MODEL)
        vectors.extend(item.embedding for item in resp.data)
    return np.asarray(vectors, dtype=np.float32)


def embed_paper(folder: Path, with_embeddings: bool = True, force: bool = False) -> str:
    """(Re)write chunks.json (+ embeddings.npy). Returns the resulting status."""
    if not force and status(folder) == "ok":
        return "ok"
    chunks = build_chunks(read_record(folder))
    contents = [c.content for c in chunks]
    meta = {"chunking_version": CHUNKING_VERSION, "chunks": [asdict(c) for c in chunks], "embedding": None}
    npy = folder / "embeddings.npy"

    if with_embeddings:
        vectors = _embed(contents)
        assert vectors.shape == (len(chunks), EMBEDDING_DIMENSIONS), vectors.shape
        np.save(npy, vectors)
        meta["embedding"] = {
            "model": OPENAI_EMBEDDING_MODEL,
            "dimensions": EMBEDDING_DIMENSIONS,
            "file": "embeddings.npy",
            "content_sha256": chunks_sha256(contents),
        }
    elif npy.exists():
        npy.unlink()  # never leave vectors that don't match chunks.json

    (folder / "chunks.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return "ok" if with_embeddings else "missing"
