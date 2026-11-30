"""
Fab2Make pipeline. Writes ONLY to the data repo (../data by default, or
$FAB2MAKE_DATA_REPO); the database is updated by `sync` / the data repo's CI.

  add            DOI / URL / PDF  ->  papers/<id>/      (re-running = redo)
  remove         delete papers/<id>/                     (then sync drops DB rows)
  embed          (re)compute chunks.json + embeddings.npy where missing/stale
  attach-pdfs    compress + add PDFs of CC-licensed papers from a folder of <id>.pdf
  list           list papers
  validate       check every paper folder (+ embedding status)
  sync           run backend `manage.py sync_papers` (make a database match the data repo)
  migrate-legacy one-time import of the original 331-paper dataset

Usage:  ./fab2make <command> --help
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .config import APP_ROOT, DATA_DIR, DATA_REPO
from .ids import normalize_doi, paper_id_from_doi


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(DATA_REPO))
    except ValueError:
        return str(path)


def _git(*args: str) -> None:
    subprocess.run(["git", "-C", str(DATA_REPO), *args], check=True, text=True)


def _commit(paths: list[Path], message: str) -> None:
    _git("add", "-A", "--", *[_rel(p) for p in paths])
    _git("commit", "-m", message)
    print(f"Committed to the data repo: {message}")
    print(f"Undo with:  git -C {DATA_REPO} revert HEAD   (then push; CI syncs)")


def _paper_folders() -> list[Path]:
    return sorted(p for p in DATA_DIR.iterdir() if p.is_dir() and not p.name.startswith(".") and (p / "paper.json").exists())


def _resolve_paper_ids(values: list[str]) -> list[str]:
    return [v if (DATA_DIR / v).is_dir() else paper_id_from_doi(normalize_doi(v)) for v in values]


# --- commands ------------------------------------------------------------------------------


def cmd_add(args) -> None:
    import openai

    from .add_paper import AddOptions, add_paper

    pdf = Path(args.pdf) if args.pdf else None
    doi = args.doi
    if args.source:
        if Path(args.source).suffix.lower() == ".pdf" and Path(args.source).exists():
            pdf = pdf or Path(args.source)
        else:
            doi = doi or args.source
    if not doi and not pdf:
        sys.exit("Give a DOI / DOI URL, or a PDF (with --doi if the PDF has no DOI printed in it).")

    if doi:
        existing = DATA_DIR / paper_id_from_doi(doi)
        if existing.exists() and not args.yes:
            if input(f"{_rel(existing)} exists. Redo and overwrite it? [y/N] ").strip().lower() not in ("y", "yes"):
                sys.exit("Aborted.")

    try:
        folder = add_paper(
            AddOptions(
                doi=doi,
                pdf=pdf,
                html_url=args.html_url,
                html_file=Path(args.html_file) if args.html_file else None,
                figures_dir=Path(args.figures_dir) if args.figures_dir else None,
                try_acm_html=not args.no_acm_html,
                videos=args.video or [],
                find_video=not args.no_video,
                reuse_llm=args.reuse_llm,
                headless=args.headless,
            )
        )
    except openai.OpenAIError as e:
        sys.exit(f"\n✗ OpenAI API error: {e}\n  Nothing was written to the data repo. Fix the problem and rerun "
                 "(add --reuse-llm to keep LLM results that already succeeded).")

    record = json.loads((folder / "paper.json").read_text(encoding="utf-8"))
    print(f"\n✓ {record['title']}\n  {_rel(folder)}/")
    if args.commit:
        _commit([folder], f"Add paper {record['paper_id']}: {record['title'][:60]}")
    else:
        print(f"\nNext: review the folder, then in {DATA_REPO}:\n"
              f"  git add {_rel(folder)} && git commit -m 'Add paper {record['paper_id']}' && git push\n"
              "  (CI syncs the database and republishes images/PDFs)")


def cmd_remove(args) -> None:
    removed = []
    for pid in _resolve_paper_ids(args.papers):
        folder = DATA_DIR / pid
        if not folder.exists():
            print(f"  ? {pid}: not in the data repo")
            continue
        if not args.yes and input(f"Delete {_rel(folder)}? [y/N] ").strip().lower() not in ("y", "yes"):
            continue
        shutil.rmtree(folder)
        removed.append(folder)
        print(f"  - removed {pid}")
    if removed and args.commit:
        _commit(removed, f"Remove paper(s) {', '.join(p.name for p in removed)}")
    elif removed:
        print("Next: commit + push the deletion (CI sync deletes the rows and vectors).")


def cmd_embed(args) -> None:
    import openai

    from . import embeddings

    folders = [DATA_DIR / pid for pid in _resolve_paper_ids(args.papers)] if args.papers else _paper_folders()
    counts = {"ok": 0, "missing": 0, "updated": 0}
    for folder in folders:
        before = embeddings.status(folder)
        if before == "ok" and not args.force:
            counts["ok"] += 1
            continue
        try:
            embeddings.embed_paper(folder, with_embeddings=not args.chunks_only, force=True)
        except openai.OpenAIError as e:
            sys.exit(f"✗ {folder.name}: OpenAI API error: {e}\n  ({counts['updated']} papers embedded before the error)")
        counts["missing" if args.chunks_only else "updated"] += 1
        print(f"  {'chunked' if args.chunks_only else 'embedded'} {folder.name} (was {before})")
    print(f"{len(folders)} papers: {counts['ok']} already up to date, {counts['updated']} embedded, "
          f"{counts['missing']} chunked without embeddings")


def cmd_attach_pdfs(args) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from . import pdf_tools
    from .record import may_publish_paper_content, read_record, write_record

    src_dir = Path(args.pdf_dir)

    def work(folder: Path):
        record = read_record(folder)
        if not may_publish_paper_content(record):
            return folder.name, "skip (not CC)"
        if (folder / "paper.pdf").exists() and not args.force:
            return folder.name, "skip (already has paper.pdf)"
        src = src_dir / f"{folder.name}.pdf"
        if not src.exists():
            return folder.name, "MISSING source PDF"
        out = pdf_tools.compress_pdf(src, folder / "paper.pdf")
        record["pdf"] = "paper.pdf"
        write_record(folder, record)
        return folder.name, f"{src.stat().st_size / 1e6:.1f} MB -> {out.stat().st_size / 1e6:.2f} MB"

    folders = [DATA_DIR / pid for pid in _resolve_paper_ids(args.papers)] if args.papers else _paper_folders()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (pid, msg) in enumerate(pool.map(work, folders), 1):
            if args.verbose or not msg.startswith("skip"):
                print(f"  [{i}/{len(folders)}] {pid}: {msg}")


def cmd_list(_args) -> None:
    for folder in _paper_folders():
        rec = json.loads((folder / "paper.json").read_text(encoding="utf-8"))
        n_img = len(list((folder / "images").glob("*"))) if (folder / "images").exists() else 0
        flags = ("P" if (folder / "paper.pdf").exists() else "-") + ("E" if (folder / "embeddings.npy").exists() else "-")
        print(f"{folder.name:24} {str(rec.get('publication_date') or '')[:4]:4}  img:{n_img:<3} {flags}  {rec.get('title', '')[:80]}")


def cmd_validate(_args) -> None:
    from collections import Counter

    from . import embeddings
    from .record import validate_folder

    folders = _paper_folders()
    problems = [msg for f in folders for msg in validate_folder(f)]
    for msg in problems:
        print("  ✗", msg)
    emb = Counter(embeddings.status(f) for f in folders)
    print(f"{len(folders)} papers checked, {len(problems)} problem(s). "
          f"Embeddings: {emb['ok']} ok, {emb['stale']} stale, {emb['missing']} missing"
          + ("  → run ./fab2make embed" if emb["stale"] or emb["missing"] else ""))
    sys.exit(1 if problems else 0)


def cmd_sync(args) -> None:
    cmd = [sys.executable, str(APP_ROOT / "backend" / "manage.py"), "sync_papers", "--data-dir", str(DATA_DIR), *args.sync_args]
    sys.exit(subprocess.call(cmd))


def cmd_migrate_legacy(args) -> None:
    from .legacy import migrate

    migrate(Path(args.reference_dir), only=args.paper or None, workers=args.workers)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="fab2make", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="add or redo a paper")
    p.add_argument("source", nargs="?", help="DOI, DOI/ACM URL, or path to a PDF")
    p.add_argument("--doi", help="DOI (if `source` is a PDF without a printed DOI)")
    p.add_argument("--pdf", help="use this PDF instead of downloading it")
    p.add_argument("--html-url", help="web page of the paper to take figures from (ACM HTML, arXiv HTML, …)")
    p.add_argument("--html-file", help="a saved copy of that page ('Save Page As… > Webpage, Complete')")
    p.add_argument("--figures-dir", help="folder of figure images you prepared (Figure_1.png, …); overrides all")
    p.add_argument("--no-acm-html", action="store_true", help="don't try ACM's HTML version for figures")
    p.add_argument("--video", action="append", help="video URL (repeatable); skips the YouTube lookup")
    p.add_argument("--no-video", action="store_true", help="skip the YouTube lookup")
    p.add_argument("--reuse-llm", action="store_true", help="reuse cached LLM outputs from a previous run")
    p.add_argument("--headless", action="store_true", help="run the fallback browser headless")
    p.add_argument("--commit", action="store_true", help="git-commit the paper folder in the data repo")
    p.add_argument("-y", "--yes", action="store_true", help="overwrite an existing paper without asking")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("remove", help="delete paper folder(s)")
    p.add_argument("papers", nargs="+", help="paper IDs or DOIs")
    p.add_argument("--commit", action="store_true")
    p.add_argument("-y", "--yes", action="store_true")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("embed", help="compute chunks + embeddings where missing or stale")
    p.add_argument("papers", nargs="*", help="paper IDs (default: all)")
    p.add_argument("--force", action="store_true", help="re-embed even if up to date")
    p.add_argument("--chunks-only", action="store_true", help="write chunks.json without calling OpenAI")
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("attach-pdfs", help="compress and add PDFs for CC-licensed papers")
    p.add_argument("pdf_dir", help="folder containing <paper_id>.pdf files")
    p.add_argument("papers", nargs="*", help="paper IDs (default: all)")
    p.add_argument("--force", action="store_true", help="replace existing paper.pdf")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_attach_pdfs)

    sub.add_parser("list", help="list papers (flags: P=pdf, E=embeddings)").set_defaults(func=cmd_list)
    sub.add_parser("validate", help="check all paper folders").set_defaults(func=cmd_validate)

    p = sub.add_parser("sync", help="sync a database from the data repo (manage.py sync_papers)")
    p.add_argument("sync_args", nargs=argparse.REMAINDER, help="passed through, e.g. --dry-run, --full, --paper ID")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("migrate-legacy", help="import the original dataset (one-time)")
    p.add_argument("reference_dir", help='path to the old "paper database" folder')
    p.add_argument("--paper", action="append", help="only these paper IDs")
    p.add_argument("--workers", type=int, default=6)
    p.set_defaults(func=cmd_migrate_legacy)

    args = parser.parse_args(argv)
    args.func(args)
