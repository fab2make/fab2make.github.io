"""
Add (or redo) one paper: DOI/PDF in -> data/papers/<paper_id>/ out.

Steps (mirroring what was done by hand for the original 331 papers):
  1. Resolve DOI + bibliographic metadata        (Crossref; was: ACM XML export)
  2. Get the PDF                                   (--pdf, or download from ACM)
  3. Full text + pictorial check                   (PyMuPDF)
  4. Structured metadata                           (LLM over the PDF, metadata_prompt.txt)
  5. Figures                                       (HTML page > pictorial > PDF crop; -> WebP)
  6. Teaser / gallery / figure URLs                (same rules as before)
  7. Video link                                    (YouTube Data API, optional)
  8. Distilled summary for Brainstorm              (LLM, distill_prompt.txt)
  9. Write papers/<id>/ in the data repo          (atomic replace; compressed
                                                   PDF + text only for CC papers)
 10. Chunks + embeddings                          (chunks.json, embeddings.npy)

Intermediate results are cached in .cache/pipeline/<paper_id>/ so a failed
or repeated run can reuse them (--reuse-llm skips paying for LLM calls again).
"""

import datetime as dt
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import PIPELINE_VERSION, bibliographic, embeddings, figures, llm, pdf_tools, video
from .config import CACHE_DIR, OPENAI_MODEL_DISTILL, OPENAI_MODEL_METADATA
from .fetch import download_pdf
from .ids import normalize_doi, paper_id_from_doi
from .record import may_publish_paper_content, paper_dir, write_paper_folder


@dataclass
class AddOptions:
    doi: str | None = None
    pdf: Path | None = None
    html_url: str | None = None
    html_file: Path | None = None
    figures_dir: Path | None = None
    try_acm_html: bool = True
    videos: list[str] = field(default_factory=list)
    find_video: bool = True
    reuse_llm: bool = False
    headless: bool = False


def _step(n: int, total: int, msg: str):
    print(f"[{n}/{total}] {msg}")


def _doi_from_pdf(pdf: Path) -> str | None:
    import re

    text = pdf_tools.plain_text(pdf)[:20000]
    m = re.search(r"(?:doi\.org/|DOI:?\s*)(10\.\d{4,9}/[^\s]+)", text, re.I)
    return normalize_doi(m.group(1)) if m else None


def add_paper(opts: AddOptions) -> Path:
    total = 10

    # 1. DOI + bibliographic metadata --------------------------------------------------
    _step(1, total, "Resolving DOI and bibliographic metadata (Crossref)")
    doi = normalize_doi(opts.doi) if opts.doi else (_doi_from_pdf(opts.pdf) if opts.pdf else None)
    if not doi:
        raise SystemExit("Could not determine the DOI. Pass it with --doi.")
    paper_id = paper_id_from_doi(doi)
    work = CACHE_DIR / paper_id
    work.mkdir(parents=True, exist_ok=True)
    print(f"      DOI {doi}  ->  paper_id {paper_id}")

    try:
        msg = bibliographic.fetch_crossref(doi)
        (work / "crossref.json").write_text(json.dumps(msg, indent=2), encoding="utf-8")
        biblio = bibliographic.from_crossref(msg)
    except Exception as e:
        print(f"      ⚠ Crossref lookup failed ({e}); continuing with PDF-derived fields")
        biblio = {}

    # 2. PDF ---------------------------------------------------------------------------
    _step(2, total, "Getting the PDF")
    pdf = work / "paper.pdf"
    if opts.pdf:
        shutil.copyfile(opts.pdf, pdf)
    elif not pdf.exists():
        download_pdf(doi, pdf, headless=opts.headless)
    print(f"      {pdf.stat().st_size / 1e6:.1f} MB")

    # 3. Full text + pictorial -------------------------------------------------------------
    _step(3, total, "Extracting full text")
    fulltext = pdf_tools.fulltext(pdf)
    plain = pdf_tools.plain_text(pdf)
    pictorial = pdf_tools.is_pictorial(pdf)
    print(f"      {len(fulltext):,} chars; pictorial={pictorial}")

    record: dict = {
        "paper_id": paper_id,
        "doi": doi,
        "doi_url": f"https://doi.org/{doi}",
        "title": biblio.get("title") or "",
        "abstract": biblio.get("abstract") or bibliographic.abstract_from_text(plain),
        "author_details": biblio.get("author_details") or [],
        "publication_date": biblio.get("publication_date"),
        "conference_full_name": biblio.get("conference_full_name", ""),
        "conference_acronym": biblio.get("conference_acronym", ""),
        "ccs_concepts": bibliographic.ccs_from_text(plain),
        "license": biblio.get("license", ""),
        "is_cc_4.0_license": bool(biblio.get("is_cc_4.0_license")),
        "is_pictorial": pictorial,
    }
    # License: Crossref lists ACM's generic copyright URL even for CC papers, so check
    # the notice printed in the paper, then OpenAlex (papers opened later via ACM Open).
    if not record["is_cc_4.0_license"]:
        notice = bibliographic.cc_license_from_text(plain)
        oa_license = None if notice else bibliographic.openalex_cc_license(doi)
        if notice:
            record["license"], record["is_cc_4.0_license"] = notice, True
            print(f"      license (printed in the paper): {notice}")
        elif oa_license:
            version = "4.0"
            record["license"] = f"https://creativecommons.org/licenses/{oa_license[3:]}/{version}/"
            record["is_cc_4.0_license"] = True
            print(f"      license (OpenAlex): {oa_license} — not printed in the PDF; verify on {record['doi_url']}")
    print(f"      CC-licensed: {record['is_cc_4.0_license']}  ({record['license'][:80]})")
    if not record["title"]:
        raise SystemExit("No title found (Crossref failed). Check the DOI or network and retry.")

    # 4. LLM metadata ------------------------------------------------------------------------
    _step(4, total, f"Generating structured metadata ({OPENAI_MODEL_METADATA})")
    meta_cache = work / "metadata.json"
    if opts.reuse_llm and meta_cache.exists():
        metadata = json.loads(meta_cache.read_text(encoding="utf-8"))
        print("      reused cached metadata")
    else:
        llm_pdf = pdf_tools.pdf_for_llm(pdf, work)
        if llm_pdf is None:
            print("      PDF too large to send inline even after shrinking; sending text only")
        metadata = llm.generate_metadata(llm_pdf, fulltext)
        meta_cache.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    record.update(metadata)

    # 5. Figures ------------------------------------------------------------------------------
    _step(5, total, "Collecting figures")
    images, source = {}, None
    if opts.figures_dir:
        images, source = figures.figures_from_dir(opts.figures_dir), "manual"
    if not images and (opts.html_url or opts.html_file):
        images, source = figures.figures_from_html(opts.html_url, opts.html_file, headless=opts.headless), "html"
    if not images and opts.try_acm_html and doi.startswith("10.1145/") and not pictorial:
        try:
            images, source = figures.figures_from_html(figures.acm_html_url(doi), headless=opts.headless), "html"
        except Exception as e:
            print(f"      ACM HTML not usable ({e.__class__.__name__}: {str(e).splitlines()[0][:120]})")
    if not images and pictorial:
        images, source = figures.figures_from_pictorial(pdf), "pictorial"
    if not images:
        images, source = figures.figures_from_pdf(pdf), "pdf-heuristic"
        if images:
            print("      ⚠ figures were cropped heuristically from the PDF — review data/papers/"
                  f"{paper_id}/images/ and use --figures-dir to override")
    print(f"      {len(images)} figures from {source}")

    images_dir = work / "images"
    if images_dir.exists():
        shutil.rmtree(images_dir)
    rel_paths = figures.write_images(images, images_dir)
    record["has_html"] = source == "html"

    # 6. Teaser / gallery ---------------------------------------------------------------------
    _step(6, total, "Linking figures to teaser / gallery / summaries")
    figures.attach_figure_urls(record, rel_paths)
    print(f"      teaser: {len(record['teaser'])}, gallery: {len(record['image_gallery'])}")

    # 7. Video ----------------------------------------------------------------------------------
    _step(7, total, "Looking up video")
    links = list(opts.videos)
    if not links and opts.find_video:
        try:
            links = video.find_videos(record["title"])
        except Exception as e:
            print(f"      ⚠ video lookup failed: {e}")
    record["video_link"] = links
    print(f"      {len(links)} video link(s)")

    # 8. Distilled summary -----------------------------------------------------------------------
    _step(8, total, f"Distilling summary for Brainstorm ({OPENAI_MODEL_DISTILL})")
    distill_cache = work / "distilled.txt"
    if opts.reuse_llm and distill_cache.exists():
        record["distilled_summary"] = distill_cache.read_text(encoding="utf-8")
    else:
        record["distilled_summary"] = llm.distill(record)
        distill_cache.write_text(record["distilled_summary"], encoding="utf-8")

    record["_provenance"] = {
        "pipeline_version": PIPELINE_VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "metadata_model": OPENAI_MODEL_METADATA,
        "distill_model": OPENAI_MODEL_DISTILL,
        "figures_source": source,
        "bibliographic_source": "crossref" if biblio else "pdf",
    }

    # 9. Write -------------------------------------------------------------------------------------
    existed = paper_dir(paper_id).exists()
    _step(9, total, ("Replacing" if existed else "Writing") + f" papers/{paper_id}/")
    small_pdf = None
    if may_publish_paper_content(record):
        small_pdf = pdf_tools.compress_pdf(pdf, work / "paper.compressed.pdf")
        print(f"      CC-licensed: publishing PDF ({pdf.stat().st_size / 1e6:.1f} MB -> "
              f"{small_pdf.stat().st_size / 1e6:.1f} MB) and full text")
    else:
        print("      not CC-licensed: PDF and full text are used for metadata only, not published")
    folder = write_paper_folder(record, images_dir, fulltext, small_pdf)

    # 10. Chunks + embeddings ------------------------------------------------------------------------
    _step(10, total, "Chunking and embedding")
    try:
        embeddings.embed_paper(folder, force=True)
        print("      embeddings.npy written")
    except Exception as e:
        embeddings.embed_paper(folder, with_embeddings=False, force=True)
        print(f"      ⚠ embedding failed ({e.__class__.__name__}); wrote chunks.json only. "
              f"Run `./fab2make embed {paper_id}` later — until then the paper is not in AI search.")
    return folder
