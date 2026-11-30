"""Turn repo-relative media paths in paper records into absolute URLs."""

from typing import Any


def resolve_media_url(path: str, paper_id: str, media_base_url: str) -> str:
    """'images/Figure_1.webp' -> '{base}/papers/<id>/images/Figure_1.webp'.

    Absolute URLs (http/https) are returned unchanged, so legacy or external
    links keep working.
    """
    if not path or path.startswith(("http://", "https://", "//")):
        return path
    return f"{media_base_url.rstrip('/')}/papers/{paper_id}/{path.lstrip('/')}"


def resolve_media_urls(value: Any, paper_id: str, media_base_url: str) -> Any:
    """Return a deep copy of `value` with every {"url": <relative path>} resolved."""
    if isinstance(value, list):
        return [resolve_media_urls(v, paper_id, media_base_url) for v in value]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k == "url" and isinstance(v, str):
                out[k] = resolve_media_url(v, paper_id, media_base_url)
            else:
                out[k] = resolve_media_urls(v, paper_id, media_base_url)
        return out
    return value
