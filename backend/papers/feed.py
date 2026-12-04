"""The default paper feed ("Discover" / "For You").

Ordering is a seeded, weighted random shuffle:

- The browser sends a random `seed` per page load, so every visit shows a new
  order, while infinite-scroll pages of the same visit stay consistent.
- Anonymous users get a uniform shuffle.
- Logged-in users' profile choices ("Interests & Expertise", "Fabrication &
  Focus" machines) give matching papers more weight, so they tend to come first
  without crowding out everything else.

Profile options are short labels ("Textile", "Laser Cutter") while paper tags are
free text written by an LLM ("Smart Textiles", "Laser Cutting", "CO2 Laser
Cutter"), so each option maps to keywords matched as substrings in the
relevant tag fields.
"""

import math
import random
import re

from django.db.models import Max

from .models import Paper

# Tag fields, grouped. D = domain, M = fabrication method, H = off-the-shelf hardware,
# T = materials.
FIELDS = {
    "D": lambda m: m.get("Domain_Tags"),
    "M": lambda m: m.get("Fabrication_Method_Tags"),
    "H": lambda m: (m.get("Hardware_Tags") or {}).get("off_the_shelf_hardware"),
    "T": lambda m: m.get("Material_Tags"),
}

# Profile option -> (keyword patterns, fields to search). Each pattern is a regex that
# must start at a word boundary, so "fabrics?\b" matches "cotton fabric" but not
# "fabrication". Keywords were chosen from the tags that actually occur in the dataset
# (check with `manage.py feed_keywords`). Keep option names in sync with ALL_INTERESTS /
# ALL_MACHINES in frontend/src/pages/ProfilePage.jsx; unknown options fall back to
# matching their own name in all fields.
PRINT_3D = ["3d print", "4d print", "fdm", "fff", "fused filament", "fused deposition"]
LASER = ["laser cut", "laser engrav"]
INTERESTS = {
    "3D Printing": (PRINT_3D, "DMH"),
    "Textile": (["textile", "e-textile", "fabrics?\\b", "knit", "weav", "loom", "embroider", "sewing",
                 "yarn", "crochet", "braid"], "DMHT"),
    "Laser cutting": (LASER, "DMH"),
    "Wearable": (["wearable", "on-body", "fashion"], "D"),
    "Electronics": (["electronic", "e-textile", "circuit", "physical computing", "pcb", "solder",
                     "microcontroller", "arduino", "raspberry pi", "esp32", "teensy", "breadboard",
                     "multimeter", "conductive"], "DMHT"),
    "Sustainability": (["sustainab", "recycl", "zero waste", "compost"], "DMT"),
    "Woodworking": (["wood(?!-?fill)", "plywood", "veneer"], "MHT"),
    "Robotic": (["robot"], "DMH"),
    "Assistive Technology": (["assistive"], "D"),
}
MACHINES = {
    "3D Printer": (PRINT_3D, "MH"),
    "Laser Cutter": (LASER, "MH"),
    "Sewing Machine": (["sewing"], "MH"),
    "Vinyl Cutter": (["vinyl cut", "cutting plotter", "plotter cutting", "cricut"], "MH"),
    "CNC": (["cnc(?! sewing)", "milling machine", "shopbot"], "MH"),
    "Inkjet Printer": (["inkjet"], "MH"),
    "Knitting Machine": (["knitting machine", "machine knit", "weft knit", "jacquard knit",
                          "intarsia"], "MH"),
}

# Weight of a paper = 1 + BOOST * (number of matched profile options, capped).
# With a typical 2–3 option profile, about 70–80% of the first page matches the
# profile and the rest is exploration (see papers/tests.py).
BOOST = 4.0
MAX_MATCHES = 3

_tag_cache: dict = {}


def _paper_tag_text() -> dict[str, dict[str, str]]:
    """paper_id -> {field group: lowercased tag text}, cached until the next sync."""
    stamp = Paper.objects.aggregate(m=Max("synced_at"))["m"], Paper.objects.count()
    if _tag_cache.get("stamp") != stamp:
        texts = {}
        for pid, meta in Paper.objects.values_list("id", "raw_metadata"):
            meta = meta or {}
            texts[pid] = {
                key: " | ".join(str(t) for t in (get(meta) or [])).lower() for key, get in FIELDS.items()
            }
        _tag_cache.update(stamp=stamp, texts=texts)
    return _tag_cache["texts"]


def _pattern(keywords) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(keywords) + ")")


def _rules(profile) -> list[tuple[re.Pattern, str]]:
    rules = []
    for options, table in ((profile.interests, INTERESTS), (profile.machines, MACHINES)):
        for option in options or []:
            keywords, groups = table.get(option) or ([re.escape(str(option).lower())], "DMHT")
            rules.append((_pattern(keywords), groups))
    return rules


def profile_match_counts(profile, paper_ids) -> dict[str, int]:
    """Number of the profile's options each paper matches."""
    rules = _rules(profile) if profile else []
    if not rules:
        return {}
    texts = _paper_tag_text()
    counts = {}
    for pid in paper_ids:
        fields = texts.get(pid)
        if not fields:
            continue
        n = sum(1 for pattern, groups in rules if any(pattern.search(fields[g]) for g in groups))
        if n:
            counts[pid] = n
    return counts


def user_profile(user):
    if not getattr(user, "is_authenticated", False):
        return None
    return getattr(user, "profile", None)


def discover_order(paper_ids, seed: str, profile=None) -> list[str]:
    """Seeded weighted shuffle (Efraimidis–Spirakis): key = log(u) / weight, highest first.

    Same seed + same profile -> same order, so pagination is stable.
    """
    ids = sorted(paper_ids)
    rng = random.Random(str(seed))
    counts = profile_match_counts(profile, ids)
    keyed = []
    for pid in ids:
        u = rng.random() or 1e-12
        weight = 1.0 + BOOST * min(counts.get(pid, 0), MAX_MATCHES)
        keyed.append((math.log(u) / weight, pid))
    keyed.sort(reverse=True)
    return [pid for _, pid in keyed]
