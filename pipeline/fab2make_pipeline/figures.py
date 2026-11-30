"""
Figure images: collect from the paper's HTML page (preferred), a PDF, or a
folder you provide; normalise to WebP; build the teaser / gallery lists.

Order of preference (same as the original workflow, see the old
"Upload Image to AWS S3/README.md"):
  1. --figures-dir   images you curated yourself (Figure_1.png, fig2.jpg, …)
  2. HTML version    --html-url / --html-file, or ACM's HTML page for the DOI
  3. pictorial       first PDF page becomes Figure 1
  4. PDF heuristic   crop "Figure N" regions from the PDF (review the result!)
"""

import io
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from PIL import Image

from . import pdf_tools
from .config import IMAGE_MAX_SIDE, IMAGE_QUALITY
from .fetch import browser_fetch, http_get

FIG_NUM_PATTERNS = [
    re.compile(r"^(?:fig|f)(\d+)$", re.I),  # ACM: id="fig3"; Elsevier-ish: F3
    re.compile(r"\.F(\d+)$"),  # arXiv/LaTeXML: id="S2.F3"
    re.compile(r"^(?:figure|fig)[-_ ]?(\d+)$", re.I),
]
# "Figure 3:" / "Fig. 3." — but not section-numbered "Figure 2.1"
CAPTION_NUM = re.compile(r"^\s*(?:Figure|Fig\.)\s*(\d+)(?![.\d]\d)", re.I)
IMG_ATTRS = ("data-viewer-src", "data-lg-src", "data-large-src", "data-src", "src")


def figure_number(fig_tag) -> int | None:
    """The number used in the caption ("Figure 3") — which is what the LLM
    metadata refers to — falling back to the element id (fig3, S2.F3)."""
    cap = fig_tag.find(["figcaption", "caption"])
    if cap:
        m = CAPTION_NUM.match(cap.get_text(" ", strip=True))
        if m:
            return int(m.group(1))
    fid = fig_tag.get("id") or ""
    for pat in FIG_NUM_PATTERNS:
        m = pat.search(fid)
        if m:
            return int(m.group(1))
    return None


def _best_src(img) -> str | None:
    for attr in IMG_ATTRS:
        if img.get(attr):
            return img[attr]
    srcset = img.get("srcset")
    if srcset:  # pick the largest candidate
        return srcset.split(",")[-1].strip().split(" ")[0]
    return None


def figure_urls_from_html(html: str, base_url: str) -> dict[int, str]:
    """Map figure number -> absolute image URL for every top-level <figure>."""
    soup = BeautifulSoup(html, "lxml")
    found: dict[int, str] = {}
    for fig in soup.find_all("figure"):
        if fig.find_parent("figure") is not None:
            continue  # sub-figure; the parent is handled
        num = figure_number(fig)
        if num is None or num in found:
            continue
        img = fig.find("img")
        src = _best_src(img) if img else None
        if src and not src.startswith("data:"):
            found[num] = urljoin(base_url, src)
    return dict(sorted(found.items()))


def acm_html_url(doi: str) -> str:
    return f"https://dl.acm.org/doi/fullHtml/{doi}"


def figures_from_html(html_url: str | None = None, html_file: Path | None = None,
                      headless: bool = False) -> dict[int, bytes]:
    """Download every figure image referenced by an HTML version of the paper."""
    if html_file:
        html = Path(html_file).read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(html, "lxml")
        canonical = soup.find("link", rel="canonical")
        base = html_url or (canonical["href"] if canonical and canonical.get("href") else Path(html_file).resolve().as_uri())
        urls = figure_urls_from_html(html, base)
        images = {}
        for num, url in urls.items():
            if url.startswith("file://"):
                path = Path(urlparse(url).path)
                if path.exists():
                    images[num] = path.read_bytes()
            else:
                r = http_get(url, referer=base)
                if r.ok and r.headers.get("content-type", "").startswith("image"):
                    images[num] = r.content
        return images

    assert html_url
    r = None
    try:
        r = http_get(html_url)
    except Exception:
        pass
    if r is not None and r.ok and "<figure" in r.text:
        urls = figure_urls_from_html(r.text, r.url)
        images = {}
        for num, url in urls.items():
            ir = http_get(url, referer=r.url)
            if ir.ok and ir.headers.get("content-type", "").startswith("image"):
                images[num] = ir.content
        if len(images) == len(urls):
            return images

    # Blocked (e.g. Cloudflare) or images refused: use a real browser session.
    print("  · plain HTTP blocked; opening the page in a browser…")
    html, _ = browser_fetch(html_url, [], headless=headless)
    urls = figure_urls_from_html(html, html_url)
    if not urls:
        return {}
    _, blobs = browser_fetch(html_url, list(urls.values()), headless=headless)
    return {num: blobs[url] for num, url in urls.items() if url in blobs}


def figures_from_dir(folder: Path) -> dict[int, bytes]:
    images = {}
    for path in sorted(Path(folder).iterdir()):
        m = re.search(r"(?:figure|fig)[\s_\-.]*(\d+)", path.stem, re.I)
        if m and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff"}:
            images[int(m.group(1))] = path.read_bytes()
    return images


def figures_from_pictorial(pdf_path: Path) -> dict[int, bytes]:
    return {1: pdf_tools.render_page(pdf_path, 0)}


def figures_from_pdf(pdf_path: Path) -> dict[int, bytes]:
    return pdf_tools.extract_figures(pdf_path)


# --- Normalisation ---------------------------------------------------------------------


def _is_svg(data: bytes) -> bool:
    head = data[:2048].lstrip().lower()
    return head.startswith(b"<?xml") and b"<svg" in head or head.startswith(b"<svg")


def _rasterize_svg(data: bytes, max_side: int) -> bytes:
    import pymupdf

    with pymupdf.open(stream=data, filetype="svg") as doc:
        page = doc[0]
        zoom = max(1.0, max_side / max(page.rect.width, page.rect.height, 1))
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")


def to_webp(data: bytes, max_side: int = IMAGE_MAX_SIDE, quality: int = IMAGE_QUALITY) -> bytes:
    if _is_svg(data):  # some publisher figures are SVG (sometimes saved as .jpg)
        data = _rasterize_svg(data, max_side)
    im = Image.open(io.BytesIO(data))
    try:
        im.seek(0)  # first frame of GIFs
    except EOFError:
        pass
    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    im = im.convert("RGBA" if has_alpha else "RGB")
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "WEBP", quality=quality, method=4)
    return out.getvalue()


def image_filename(num: int) -> str:
    return f"Figure_{num}.webp"


def write_images(images: dict[int, bytes], images_dir: Path) -> dict[int, str]:
    """Save as WebP; return {figure number: 'images/Figure_N.webp'}."""
    images_dir.mkdir(parents=True, exist_ok=True)
    rel = {}
    for num, data in sorted(images.items()):
        try:
            (images_dir / image_filename(num)).write_bytes(to_webp(data))
        except Exception as e:
            print(f"  ⚠ Figure {num}: could not convert image ({e}); skipped")
            continue
        rel[num] = f"images/{image_filename(num)}"
    return rel


# --- Teaser / gallery (same rules as MetaData/add other metadata.ipynb) -------------------


def _fig_num(name: str) -> int | None:
    m = re.search(r"(\d+)", name or "")
    return int(m.group(1)) if m else None


def gallery_figure_names(record: dict) -> list[str]:
    """Figures referenced by hardware/software/overview/fabrication/application
    fields, minus Figure 1 (the teaser), in numeric order."""
    names = set()
    names.update((record.get("Hardware_Tags") or {}).get("custom_hardware_image") or [])
    names.update((record.get("Software_Tags") or {}).get("custom_software_image") or [])
    names.update(record.get("Overview_Figures") or [])
    details = (record.get("Description") or {}).get("version3_details") or {}
    names.update((details.get("fab_summary") or {}).get("image") or [])
    for app in details.get("application_space") or []:
        names.update(app.get("image") or [])
    names = {n for n in names if isinstance(n, str) and _fig_num(n) is not None}
    names.discard("Figure 1")
    return sorted(names, key=_fig_num)


def attach_figure_urls(record: dict, rel_paths: dict[int, str], fallback_summaries: dict | None = None) -> None:
    """Fill Figure_Summaries[].url, teaser and image_gallery from saved images.

    `fallback_summaries` ({"Figure 1": "..."}) captions images the LLM didn't summarise.
    """
    fallback_summaries = fallback_summaries or {}
    summaries = record.get("Figure_Summaries") or []
    by_name = {}
    for fig in summaries:
        num = _fig_num(fig.get("figure", ""))
        fig["url"] = rel_paths.get(num, "") if num is not None else ""
        by_name[fig.get("figure")] = fig
    # Images that exist but the LLM didn't summarise still get an entry.
    for num, path in rel_paths.items():
        name = f"Figure {num}"
        if name not in by_name:
            entry = {"figure": name, "summary": fallback_summaries.get(name, ""), "url": path}
            summaries.append(entry)
            by_name[name] = entry
    summaries.sort(key=lambda f: _fig_num(f.get("figure", "")) or 0)
    record["Figure_Summaries"] = summaries

    teaser = by_name.get("Figure 1")
    record["teaser"] = [teaser] if teaser and teaser.get("url") else []
    record["image_gallery"] = [
        by_name[n] for n in gallery_figure_names(record) if n in by_name and by_name[n].get("url")
    ]
