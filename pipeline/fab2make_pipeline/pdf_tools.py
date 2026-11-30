"""PDF helpers: pictorial detection, full text, page renders, size reduction."""

import re
from pathlib import Path

import pymupdf as fitz

# The Responses API accepts PDFs inline (base64). Big PDFs are shrunk first.
MAX_INLINE_PDF_BYTES = 30 * 1024 * 1024


def is_pictorial(pdf_path: Path) -> bool:
    """Pictorials are laid out landscape (width > height), as in the original check."""
    with fitz.open(pdf_path) as doc:
        rect = doc[0].rect
        return rect.width > rect.height


def plain_text(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as doc:
        return "\n".join(page.get_text() for page in doc)


def fulltext(pdf_path: Path) -> str:
    """Paper body as plain text in reading order (what Agent Chat / AI Summary read)."""
    with fitz.open(pdf_path) as doc:
        pages = [page.get_text(sort=True) for page in doc]
    text = "\n\n".join(f"[page {i + 1}]\n{t.strip()}" for i, t in enumerate(pages))
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def render_page(pdf_path: Path, page_number: int = 0, zoom: float = 2.0) -> bytes:
    with fitz.open(pdf_path) as doc:
        pix = doc[page_number].get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        return pix.tobytes("png")


def pdf_for_llm(pdf_path: Path, workdir: Path) -> Path | None:
    """Return a PDF small enough to send inline, or None if it can't be shrunk."""
    if pdf_path.stat().st_size <= MAX_INLINE_PDF_BYTES:
        return pdf_path
    out = workdir / "paper_small.pdf"
    with fitz.open(pdf_path) as doc:
        try:
            doc.rewrite_images(dpi_threshold=150, dpi_target=110, quality=60)
        except Exception:
            pass
        doc.save(out, garbage=4, deflate=True)
    return out if out.stat().st_size <= MAX_INLINE_PDF_BYTES else None


# --- Heuristic figure extraction (fallback when no HTML version exists) ------------------

CAPTION_RE = re.compile(r"^\s*(?:Figure|Fig\.)\s*(\d+)\s*[:.|]", re.I)


def extract_figures(pdf_path: Path, zoom: float = 2.5) -> dict[int, bytes]:
    """Crop 'Figure N' regions from the PDF.

    For each caption block on a page, take the union of images/vector drawings
    that sit above the caption (and below the previous caption) and overlap it
    horizontally. Good enough for typical two-column ACM layouts, but always
    review the output — this is the step the original workflow checked by hand.
    """
    figures: dict[int, bytes] = {}
    with fitz.open(pdf_path) as doc:
        for page in doc:
            blocks = page.get_text("blocks")
            captions = []
            for b in blocks:
                m = CAPTION_RE.match(b[4] or "")
                if m:
                    captions.append((int(m.group(1)), fitz.Rect(b[:4])))
            if not captions:
                continue

            graphics = [fitz.Rect(info["bbox"]) for info in page.get_image_info()]
            for d in page.get_drawings():
                r = d.get("rect")
                if r and r.width > 8 and r.height > 8 and r.width < page.rect.width * 0.98:
                    graphics.append(fitz.Rect(r))
            if not graphics:
                continue

            # Ignore running headers / footers: single wide-ish text lines in the
            # top or bottom 10% of the page (never closer than 6% to the edge).
            h = page.rect.height
            top, bottom = page.rect.y0 + h * 0.06, page.rect.y1 - h * 0.06
            for b in blocks:
                line_like = b[3] - b[1] < 20 and b[2] - b[0] > 120
                if line_like and b[3] < page.rect.y0 + h * 0.10:
                    top = max(top, b[3] + 2)
                if line_like and b[1] > page.rect.y1 - h * 0.10:
                    bottom = min(bottom, b[1] - 2)
            graphics = [g & fitz.Rect(page.rect.x0, top, page.rect.x1, bottom) for g in graphics]
            graphics = [g for g in graphics if not g.is_empty]

            captions.sort(key=lambda c: c[1].y0)
            for idx, (num, cap) in enumerate(captions):
                if num in figures:
                    continue
                upper = max([c[1].y1 for c in captions[:idx] if c[1].y1 <= cap.y0] or [top])
                region = fitz.Rect()
                for g in graphics:
                    horizontally = g.x1 > cap.x0 - 20 and g.x0 < cap.x1 + 20
                    if horizontally and g.y1 <= cap.y0 + 4 and g.y0 >= upper - 2:
                        region |= g
                if region.is_empty or region.width < 40 or region.height < 40:
                    continue
                # Grow the region to include in-figure text (labels, axes) that
                # touches it and sits within its horizontal span.
                grown = True
                while grown:
                    grown = False
                    for b in blocks:
                        r = fitz.Rect(b[:4])
                        if CAPTION_RE.match(b[4] or "") or r in region or r.y0 < max(upper, top) - 1 or r.y1 > cap.y0 + 1:
                            continue
                        inside_x = r.x0 >= region.x0 - 6 and r.x1 <= region.x1 + 6
                        touching = r.y1 >= region.y0 - 10 and r.y0 <= region.y1 + 10
                        if inside_x and touching:
                            region |= r
                            grown = True
                region = (region + (-4, -4, 4, 4)) & fitz.Rect(page.rect.x0, top, page.rect.x1, bottom)
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=region)
                figures[num] = pix.tobytes("png")
    return figures


# --- Compression for publishing -----------------------------------------------------------


def compress_pdf(src: Path, dst: Path, dpi: int | None = None) -> Path:
    """Write a smaller copy of `src` to `dst` for publishing on the website.

    Images are downsampled to `dpi` and re-encoded as JPEG (q75); text, fonts
    and vector graphics are kept, so the text stays selectable/searchable.
    Uses Ghostscript when available (best results), else PyMuPDF. If the
    result isn't smaller, the original is copied.
    """
    import shutil
    import subprocess

    from .config import PDF_IMAGE_DPI

    dpi = dpi or PDF_IMAGE_DPI
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp.pdf")
    if shutil.which("gs"):
        subprocess.run(
            [
                "gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.6", "-dNOPAUSE", "-dBATCH", "-dQUIET",
                "-dDetectDuplicateImages=true",
                "-dDownsampleColorImages=true", f"-dColorImageResolution={dpi}", "-dColorImageDownsampleThreshold=1.2",
                "-dDownsampleGrayImages=true", f"-dGrayImageResolution={dpi}", "-dGrayImageDownsampleThreshold=1.2",
                "-dDownsampleMonoImages=true", "-dMonoImageResolution=300",
                "-dColorImageDownsampleType=/Bicubic", "-dGrayImageDownsampleType=/Bicubic",
                "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
                "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
                "-dJPEGQ=75", f"-sOutputFile={tmp}", str(src),
            ],
            check=True,
            timeout=900,
        )
    else:
        with fitz.open(src) as doc:
            doc.rewrite_images(dpi_threshold=int(dpi * 1.2), dpi_target=dpi, quality=75)
            doc.save(tmp, garbage=4, deflate=True)

    ok = tmp.exists() and tmp.stat().st_size > 0
    if ok:
        with fitz.open(tmp) as check:  # must still open with the same page count
            with fitz.open(src) as orig:
                ok = len(check) == len(orig)
    if ok and tmp.stat().st_size < src.stat().st_size:
        tmp.replace(dst)
    else:
        tmp.unlink(missing_ok=True)
        shutil.copyfile(src, dst)
    return dst
