"""LLM steps: structured metadata from the PDF, and the distilled summary."""

import base64
import copy
import json
from functools import lru_cache
from pathlib import Path

from openai import OpenAI

from .config import OPENAI_MODEL_DISTILL, OPENAI_MODEL_METADATA, PROMPTS_DIR

# Keys the metadata prompt must return (see prompts/metadata_prompt.txt).
LLM_FIELDS = [
    "Domain_Tags", "Research_Type", "Fabrication_Method_Tags", "Material_Tags", "Component_Tags",
    "Hardware_Tags", "Software_Tags", "Documentation_URL", "Overview_Figures", "Description",
    "Reusable_Techniques", "Inspirational_Takeaways", "Required_Skills", "Figure_Summaries",
]


@lru_cache(maxsize=1)
def client() -> OpenAI:
    return OpenAI()


def _prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def parse_json_object(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object in model output")
    return json.loads(text[start : end + 1])


def generate_metadata(pdf_path: Path | None, fulltext: str, model: str = OPENAI_MODEL_METADATA) -> dict:
    """Run the metadata prompt over the paper.

    Sends the PDF itself when possible (so the model sees the figures, which
    matters for Figure_Summaries); otherwise the extracted text.
    """
    instructions = _prompt("metadata_prompt.txt")
    if pdf_path is not None:
        b64 = base64.b64encode(pdf_path.read_bytes()).decode()
        paper_part = {"type": "input_file", "filename": "paper.pdf", "file_data": f"data:application/pdf;base64,{b64}"}
    else:
        paper_part = {"type": "input_text", "text": f"<paper_text>\n{fulltext}\n</paper_text>"}

    response = client().responses.create(
        model=model,
        input=[{"role": "user", "content": [paper_part, {"type": "input_text", "text": instructions}]}],
        text={"format": {"type": "json_object"}},
    )
    data = parse_json_object(response.output_text)
    missing = [k for k in LLM_FIELDS if k not in data]
    if missing:
        print(f"  ⚠ metadata is missing fields: {', '.join(missing)}")
    return data


# Fields removed before distilling (same as Brainstorm Search/clean_metadata.ipynb).
_CONCISE_DROP = [
    "Research_Type", "Material_Tags", "Component_Tags", "Hardware_Tags", "Software_Tags",
    "Documentation_URL", "Overview_Figures", "Required_Skills", "Figure_Summaries", "license",
    "doi_url", "doi", "conference_full_name", "is_cc_4.0_license", "author_details",
    "conference_acronym", "ccs_concepts", "publication_date", "video_link", "is_pictorial",
    "teaser", "image_gallery", "has_html", "distilled_summary", "paper_id", "publisher", "_provenance",
]


def concise_record(record: dict) -> dict:
    data = copy.deepcopy(record)
    for key in _CONCISE_DROP:
        data.pop(key, None)
    details = (data.get("Description") or {}).get("version3_details") or {}
    (details.get("fab_summary") or {}).pop("image", None)
    details.pop("performance_highlights", None)
    for app in details.get("application_space") or []:
        for key in ("image", "material_tags", "component_tags", "off_the_shelf_hardware", "off_the_shelf_software"):
            app.pop(key, None)
    title, abstract = data.pop("title", ""), data.pop("abstract", "")
    return {"title": title, "abstract": abstract, **data}


def distill(record: dict, model: str = OPENAI_MODEL_DISTILL) -> str:
    prompt = _prompt("distill_prompt.txt").format(json_data=json.dumps(concise_record(record), indent=2, ensure_ascii=False))
    response = client().responses.create(
        model=model, input=[{"role": "user", "content": [{"type": "input_text", "text": prompt}]}]
    )
    return response.output_text.strip()
