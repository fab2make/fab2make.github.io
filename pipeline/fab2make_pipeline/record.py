"""The paper record (paper.json) and its folder in the data repo.

    papers/<paper_id>/
      paper.json        record (bibliographic + LLM metadata + figure list)
      chunks.json       text chunks for semantic search (+ embedding info)
      embeddings.npy    float32 [n_chunks, 1536], row i = chunks[i]
      images/           Figure_N.webp
      paper.pdf         compressed PDF          (Creative-Commons papers only)
      fulltext.txt      extracted paper text    (Creative-Commons papers only)
"""

import json
import shutil
import tempfile
from pathlib import Path

from .config import DATA_DIR, PUBLISH_POLICY

# Field order in paper.json (anything else is appended after these).
FIELD_ORDER = [
    "paper_id", "doi", "doi_url", "title", "abstract", "author_details", "publication_date",
    "conference_full_name", "conference_acronym", "ccs_concepts", "license", "is_cc_4.0_license",
    "is_pictorial", "has_html", "pdf", "video_link",
    "Domain_Tags", "Research_Type", "Fabrication_Method_Tags", "Material_Tags", "Component_Tags",
    "Hardware_Tags", "Software_Tags", "Documentation_URL", "Overview_Figures", "Description",
    "Reusable_Techniques", "Inspirational_Takeaways", "Required_Skills", "Figure_Summaries",
    "teaser", "image_gallery", "distilled_summary", "_provenance",
]

REQUIRED = ["paper_id", "doi", "doi_url", "title", "Description", "Figure_Summaries", "teaser", "image_gallery"]


def ordered(record: dict) -> dict:
    out = {k: record[k] for k in FIELD_ORDER if k in record}
    out.update({k: v for k, v in record.items() if k not in out})
    return out


def may_publish_paper_content(record: dict) -> bool:
    """Whether the paper's own text/PDF may be redistributed in the public data repo."""
    if PUBLISH_POLICY == "none":
        return False
    return bool(record.get("is_cc_4.0_license"))


def paper_dir(paper_id: str) -> Path:
    return DATA_DIR / paper_id


def read_record(folder: Path) -> dict:
    return json.loads((folder / "paper.json").read_text(encoding="utf-8"))


def write_record(folder: Path, record: dict) -> None:
    (folder / "paper.json").write_text(json.dumps(ordered(record), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_paper_folder(record: dict, images_dir: Path | None, fulltext: str | None,
                       pdf_path: Path | None = None) -> Path:
    """Atomically (re)create papers/<id>/ with paper.json, images/, and — for
    CC-licensed papers — fulltext.txt and paper.pdf (already compressed).

    chunks.json / embeddings.npy are written afterwards by embeddings.embed_paper().
    """
    paper_id = record["paper_id"]
    final = paper_dir(paper_id)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{paper_id}.", dir=DATA_DIR))
    staging.chmod(0o755)
    try:
        publish = may_publish_paper_content(record)
        record.pop("pdf", None)
        if pdf_path and publish:
            shutil.copyfile(pdf_path, staging / "paper.pdf")
            record["pdf"] = "paper.pdf"
        if fulltext and publish:
            (staging / "fulltext.txt").write_text(fulltext, encoding="utf-8")
        if images_dir and images_dir.exists() and any(images_dir.iterdir()):
            shutil.copytree(images_dir, staging / "images")
        write_record(staging, record)

        if final.exists():
            backup = final.with_name(f".{paper_id}.old")
            if backup.exists():
                shutil.rmtree(backup)
            final.rename(backup)
            staging.rename(final)
            shutil.rmtree(backup)
        else:
            staging.rename(final)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return final


def validate_folder(folder: Path) -> list[str]:
    """Return a list of problems (empty == valid). Missing embeddings are reported separately."""
    problems = []
    if not (folder / "paper.json").exists():
        return [f"{folder.name}: missing paper.json"]
    try:
        record = read_record(folder)
    except json.JSONDecodeError as e:
        return [f"{folder.name}: invalid JSON ({e})"]
    for key in REQUIRED:
        if key not in record:
            problems.append(f"{folder.name}: missing field {key}")
    if record.get("paper_id") != folder.name:
        problems.append(f"{folder.name}: paper_id is {record.get('paper_id')!r}")
    for fig in record.get("Figure_Summaries") or []:
        url = fig.get("url")
        if url and not url.startswith("http") and not (folder / url).exists():
            problems.append(f"{folder.name}: {fig.get('figure')} -> {url} does not exist")
    if record.get("pdf") and not (folder / record["pdf"]).exists():
        problems.append(f"{folder.name}: pdf {record['pdf']} does not exist")
    if (folder / "paper.pdf").exists() and not record.get("is_cc_4.0_license"):
        problems.append(f"{folder.name}: paper.pdf present but the paper is not CC-licensed")
    return problems
