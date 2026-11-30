"""
One-time import of the original 331-paper dataset into data/papers/.

Sources (inside the old "paper database" folder):
  AA_FINAL_DATABASE/FINAL_METADATA.json                 records (S3 image URLs)
  Upload Image to AWS S3/FINAL Extracted Figures FROM HTML/<id>/Figure_N.*
  Upload Image to AWS S3/FINAL Extracted Figures_pictorial/<id>/Figure_N.*
  Upload Image to AWS S3/FINAL_for_nonpictorial_paper_without_html_Extracted Figures FROM PDF/<id>/Figure_N.*
  External Paper Data/Downloaded PDFs/<id>.pdf            for fulltext.txt
  Brainstorm Search/distilled_summaries.json             distilled summaries

Images that were on S3 but are not found locally are downloaded from the
(old, public) S3 URL.
"""

import json
import re
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import requests

from . import figures, pdf_tools
from .record import write_paper_folder

FIGURE_DIRS = [
    "Upload Image to AWS S3/FINAL Extracted Figures FROM HTML",
    "Upload Image to AWS S3/FINAL Extracted Figures_pictorial",
    "Upload Image to AWS S3/FINAL_for_nonpictorial_paper_without_html_Extracted Figures FROM PDF",
]


def _referenced_figures(old: dict) -> dict[int, str]:
    """{figure number: old S3 URL} for every figure the old record linked to."""
    refs = {}
    for group in (old.get("Figure_Summaries") or [], old.get("teaser") or [], old.get("image_gallery") or []):
        for fig in group:
            url = fig.get("url") or ""
            m = re.search(r"/Figure_(\d+)\.\w+$", url)
            if m:
                refs[int(m.group(1))] = url
    return refs


def _find_local(root: Path, paper_id: str, filename: str) -> Path | None:
    for d in FIGURE_DIRS:
        p = root / d / paper_id / filename
        if p.exists():
            return p
    return None


def _convert_paper(root: str, paper_id: str, old: dict, distilled: str, out_root: str) -> tuple[str, str]:
    root = Path(root)
    record = dict(old)
    record["paper_id"] = paper_id
    record["doi"] = old["doi_url"].replace("https://doi.org/", "").lower()

    # Drop author e-mail addresses: not used by the app, and the repo is public.
    record["author_details"] = [
        {k: v for k, v in a.items() if k != "email"} for a in old.get("author_details") or []
    ]
    record["distilled_summary"] = distilled

    # Images -> WebP
    work = Path(tempfile.mkdtemp(prefix=f"legacy-{paper_id}-", dir=out_root))
    try:
        images_dir = work / "images"
        images_dir.mkdir()
        pdf = root / "External Paper Data" / "Downloaded PDFs" / f"{paper_id}.pdf"
        pdf_crops = None  # lazily computed fallback

        rel_paths, notes = {}, []
        for num, url in sorted(_referenced_figures(old).items()):
            filename = url.rsplit("/", 1)[-1]
            local = _find_local(root, paper_id, filename)
            try:
                data = local.read_bytes() if local else requests.get(url, timeout=60).content
                if not local:
                    notes.append(f"Figure {num} from S3")
                if figures._is_svg(data):
                    # A few HTML figures are complex SVGs (saved as .jpg) that don't
                    # rasterise well; crop the figure from the PDF instead.
                    if pdf_crops is None:
                        pdf_crops = pdf_tools.extract_figures(pdf) if pdf.exists() else {}
                    if num not in pdf_crops:
                        raise ValueError("SVG figure and no PDF crop available")
                    data = pdf_crops[num]
                    notes.append(f"Figure {num}: SVG replaced by PDF crop")
                (images_dir / figures.image_filename(num)).write_bytes(figures.to_webp(data))
                rel_paths[num] = f"images/{figures.image_filename(num)}"
            except Exception as e:
                notes.append(f"Figure {num} FAILED ({e})")

        for fig in record.get("Figure_Summaries") or []:
            fig.pop("url", None)
        old_captions = {
            f.get("figure"): f.get("summary", "")
            for f in (old.get("teaser") or []) + (old.get("image_gallery") or [])
            if f.get("summary")
        }
        figures.attach_figure_urls(record, rel_paths, old_captions)

        # Full text from the PDF (written only if the fulltext policy allows it).
        fulltext = pdf_tools.fulltext(pdf) if pdf.exists() else None
        if not pdf.exists():
            notes.append("no PDF for full text")

        if old.get("has_html"):
            source = "html"
        elif old.get("is_pictorial"):
            source = "pictorial"
        else:
            source = "pdf-manual"
        record["_provenance"] = {
            "pipeline_version": "1.x (2025 notebooks)",
            "generated_at": "2025-08-03",
            "metadata_model": "o4-mini-2025-04-16",
            "distill_model": "gpt-4.1-mini-2025-04-14",
            "figures_source": source,
            "bibliographic_source": "acm-xml",
        }
        write_paper_folder(record, images_dir, fulltext)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return paper_id, "; ".join(notes)


def migrate(reference_dir: Path, only: list[str] | None = None, workers: int = 6) -> None:
    root = Path(reference_dir)
    old_all = json.loads((root / "AA_FINAL_DATABASE" / "FINAL_METADATA.json").read_text(encoding="utf-8"))
    distilled = json.loads((root / "Brainstorm Search" / "distilled_summaries.json").read_text(encoding="utf-8"))
    ids = [i for i in old_all if not only or i in only]
    print(f"Migrating {len(ids)} papers from {root} …")

    from .config import CACHE_DIR

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(_convert_paper, str(root), pid, old_all[pid], distilled.get(pid, ""), str(CACHE_DIR))
            for pid in ids
        ]
        for fut in as_completed(futures):
            pid, notes = fut.result()
            done += 1
            print(f"  [{done}/{len(ids)}] {pid}" + (f"  ({notes})" if notes else ""))
