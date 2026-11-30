"""Find the paper's video on YouTube by exact title (YouTube Data API v3).

Same idea as External Paper Data/find video link.ipynb, but with an API key
instead of OAuth. Skipped when YOUTUBE_API_KEY is not set.
"""

import re

import requests

from .config import YOUTUBE_API_KEY


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def find_videos(title: str, max_results: int = 5) -> list[str]:
    if not YOUTUBE_API_KEY or not title:
        return []
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={"part": "snippet", "q": f'"{title}"', "type": "video", "maxResults": max_results, "key": YOUTUBE_API_KEY},
        timeout=30,
    )
    if r.status_code == 403:
        print("  ⚠ YouTube API quota exceeded or key invalid; skipping video lookup")
        return []
    r.raise_for_status()
    wanted = _norm(title)
    # Many titles are "Name: subtitle"; match on the full title or the part before the colon.
    short = _norm(title.split(":")[0]) if ":" in title else wanted
    links = []
    for item in r.json().get("items", []):
        video_title = _norm(item["snippet"]["title"])
        if wanted in video_title or (len(short) > 12 and short in video_title):
            links.append(f"https://www.youtube.com/watch?v={item['id']['videoId']}")
    return links
