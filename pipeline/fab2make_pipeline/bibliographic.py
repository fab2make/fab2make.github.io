"""
Bibliographic metadata (title, authors, date, venue, license, abstract).

The original dataset parsed ACM's bulk-export XML. New papers use the public
Crossref API instead (works for any publisher's DOI), with PDF-text fallbacks
for fields Crossref doesn't carry (abstract, CCS concepts).
"""

import html
import re

import requests

from .config import CROSSREF_MAILTO


def fetch_crossref(doi: str) -> dict:
    headers = {"User-Agent": f"fab2make-pipeline/2.0 ({'mailto:' + CROSSREF_MAILTO if CROSSREF_MAILTO else 'research dataset tool'})"}
    r = requests.get(f"https://api.crossref.org/works/{doi}", headers=headers, timeout=30)
    if r.status_code == 404:
        raise LookupError(f"DOI {doi} not found on Crossref")
    r.raise_for_status()
    return r.json()["message"]


def _date(msg: dict) -> str | None:
    for key in ("published-print", "published", "published-online", "issued", "created"):
        parts = (msg.get(key) or {}).get("date-parts") or [[]]
        if parts and parts[0] and parts[0][0]:
            y, m, d = (list(parts[0]) + [1, 1])[:3]
            return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    return None


def _strip_jats(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return re.sub(r"^abstract[:.\s]*", "", text, flags=re.I)


def license_info(msg: dict) -> tuple[str, bool]:
    urls = [lic.get("URL", "") for lic in msg.get("license") or []]
    cc = [u for u in urls if "creativecommons.org" in u]
    if cc:
        return cc[0], True
    return (urls[0] if urls else ""), False


_CC_NOTICE = re.compile(
    r"This work is licensed under a Creative Commons [A-Za-z ,-]*?4\.0[A-Za-z ]*? License\.?",
    re.I,
)


def cc_license_from_text(text: str) -> str | None:
    """The CC 4.0 notice printed on a paper's first page, if any.

    Crossref lists ACM's generic copyright URL even for CC-licensed papers; the
    actual license appears only in the paper (and ACM's XML export, which the
    2025 build used).
    """
    head = re.sub(r"-\s*\n\s*", "-", text[:15000])  # re-join "Non-\nCommercial"
    head = re.sub(r"\s+", " ", head)
    match = _CC_NOTICE.search(head)
    return match.group(0).rstrip(".") + "." if match else None


def openalex_cc_license(doi: str) -> str | None:
    """CC license id from OpenAlex (e.g. "cc-by-nc-sa"), or None.

    Catches papers that became open access after publication (ACM Open), whose
    PDFs carry no CC notice. Returns None on any error.
    """
    try:
        r = requests.get(
            f"https://api.openalex.org/works/doi:{doi}",
            params={"select": "primary_location,best_oa_location"},
            headers={"User-Agent": "fab2make-pipeline/2.0"},
            timeout=30,
        )
        r.raise_for_status()
        work = r.json()
    except Exception:
        return None
    for key in ("primary_location", "best_oa_location"):
        lic = (work.get(key) or {}).get("license") or ""
        if lic.startswith("cc-"):
            return lic
    return None


def from_crossref(msg: dict) -> dict:
    authors = []
    for a in msg.get("author") or []:
        authors.append(
            {
                "surname": a.get("family"),
                "given_names": a.get("given"),
                "institutions": [aff.get("name") for aff in a.get("affiliation") or [] if aff.get("name")],
                **({"orcid": a["ORCID"]} if a.get("ORCID") else {}),
            }
        )
    event = msg.get("event") or {}
    license_url, is_cc = license_info(msg)
    return {
        "title": html.unescape((msg.get("title") or [""])[0]).strip(),
        "abstract": _strip_jats(msg.get("abstract", "")),
        "author_details": authors,
        "publication_date": _date(msg),
        "conference_full_name": (msg.get("container-title") or [""])[0] or event.get("name", ""),
        "conference_acronym": event.get("acronym") or (msg.get("short-container-title") or [""])[0] or "",
        "license": license_url,
        "is_cc_4.0_license": is_cc,
        "publisher": msg.get("publisher", ""),
    }


# --- Fallbacks from the PDF text ------------------------------------------------------


def abstract_from_text(text: str) -> str:
    m = re.search(
        r"\bA\s?BSTRACT\b[:.\s]*(.+?)(?:\n\s*(?:CCS\s+C\s?ONCEPTS|K\s?EYWORDS|Author Keywords|ACM Reference Format|1\s+I\s?NTRODUCTION|INTRODUCTION)\b)",
        text,
        flags=re.S | re.I,
    )
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def ccs_from_text(text: str) -> list[str]:
    m = re.search(r"CCS\s+C\s?ONCEPTS[:\s]*(.+?)(?:\n\s*(?:K\s?EYWORDS|Additional Key Words|ACM Reference Format)\b)", text, flags=re.S | re.I)
    if not m:
        return []
    body = re.sub(r"\s+", " ", m.group(1))
    concepts = []
    for part in re.split(r"[•·]", body):
        part = part.strip(" ;.")
        if part:
            concepts.append("~".join(p.strip() for p in re.split(r"→|->|;", part) if p.strip()))
    return concepts

