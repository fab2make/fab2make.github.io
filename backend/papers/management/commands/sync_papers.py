"""
Make the database match the data repo (fab2make-data/papers/).

The data repo is the source of truth, and this command is the ONLY writer of
paper rows and vectors. It never calls OpenAI: embeddings are read from each
paper's chunks.json + embeddings.npy (written by the pipeline).

  - papers in git but not in the DB       -> inserted
  - papers whose files changed in git     -> updated, vectors replaced
  - papers in the DB but no longer in git -> deleted (vectors cascade)
  - unchanged papers (same source hash)   -> skipped
  - papers without (current) embeddings   -> synced without vectors, with a warning
                                             (they show up in keyword search, not AI search)

Examples:
  python manage.py sync_papers                 # incremental sync
  python manage.py sync_papers --dry-run       # show what would change
  python manage.py sync_papers --paper 3544548.3580692
  python manage.py sync_papers --full --yes    # wipe all papers + vectors, rebuild
"""

import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from papers.models import Paper, PaperChunk

SOURCE_FILES = ("paper.json", "fulltext.txt", "chunks.json", "embeddings.npy")


def parse_date(value):
    if not value:
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def chunks_sha256(contents):
    return hashlib.sha256(json.dumps(contents, ensure_ascii=False).encode()).hexdigest()


def load_paper_dir(paper_dir: Path):
    digest = hashlib.sha256()
    for name in SOURCE_FILES:
        path = paper_dir / name
        digest.update(name.encode() + b"\0")
        if path.exists():
            digest.update(path.read_bytes())
        digest.update(b"\0")

    record = json.loads((paper_dir / "paper.json").read_text(encoding="utf-8"))
    fulltext_path = paper_dir / "fulltext.txt"
    fulltext = fulltext_path.read_text(encoding="utf-8") if fulltext_path.exists() else ""

    chunks, vectors, problem = [], None, None
    chunks_path = paper_dir / "chunks.json"
    if not chunks_path.exists():
        problem = "no chunks.json"
    else:
        meta = json.loads(chunks_path.read_text(encoding="utf-8"))
        chunks = meta.get("chunks") or []
        emb = meta.get("embedding")
        npy = paper_dir / "embeddings.npy"
        if not emb or not npy.exists():
            problem = "not embedded yet"
        elif emb.get("dimensions") != settings.EMBEDDING_DIMENSIONS:
            problem = f"embedding dimensions {emb.get('dimensions')} != {settings.EMBEDDING_DIMENSIONS}"
        elif emb.get("model") != settings.OPENAI_EMBEDDING_MODEL:
            problem = f"embedded with {emb.get('model')}, API uses {settings.OPENAI_EMBEDDING_MODEL}"
        elif emb.get("content_sha256") != chunks_sha256([c["content"] for c in chunks]):
            problem = "chunks.json does not match its embeddings"
        else:
            vectors = np.load(npy)
            if vectors.shape != (len(chunks), settings.EMBEDDING_DIMENSIONS):
                problem, vectors = f"embeddings.npy shape {vectors.shape} != ({len(chunks)}, {settings.EMBEDDING_DIMENSIONS})", None
    return record, fulltext, chunks, vectors, problem, digest.hexdigest()


class Command(BaseCommand):
    help = "Sync papers (rows + pgvector embeddings) from the data repo into the database."

    def add_arguments(self, parser):
        parser.add_argument("--data-dir", default=str(settings.PAPERS_DATA_DIR),
                            help=f"Folder with one sub-folder per paper (default: {settings.PAPERS_DATA_DIR}).")
        parser.add_argument("--paper", action="append", default=[], help="Only sync this paper ID (repeatable).")
        parser.add_argument("--full", action="store_true", help="Delete ALL papers and vectors first, then sync everything.")
        parser.add_argument("--force", action="store_true", help="Re-sync even if the source hash is unchanged.")
        parser.add_argument("--no-delete", action="store_true", help="Do not delete DB papers missing from git.")
        parser.add_argument("--dry-run", action="store_true", help="Report what would change without writing.")
        parser.add_argument("--yes", action="store_true", help="Skip the confirmation prompt for --full.")

    def handle(self, *args, **opts):
        data_dir = Path(opts["data_dir"])
        if not data_dir.is_dir():
            raise CommandError(f"Data directory not found: {data_dir}")
        only, dry = set(opts["paper"]), opts["dry_run"]

        git_ids = sorted(p.name for p in data_dir.iterdir() if not p.name.startswith(".") and (p / "paper.json").is_file())
        missing = set()
        if only:
            missing = only - set(git_ids)
            git_ids = [i for i in git_ids if i in only]

        if opts["full"] and not dry:
            if not opts["yes"]:
                answer = input(f"Delete ALL {Paper.objects.count()} papers and their vectors, then rebuild? [yes/N] ")
                if answer.strip().lower() != "yes":
                    raise CommandError("Aborted.")
            deleted, _ = Paper.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Wiped {deleted} rows (papers + chunks)."))

        db_hashes = dict(Paper.objects.values_list("id", "source_hash"))
        if only:
            to_delete = {i for i in missing if i in db_hashes}
        elif opts["no_delete"]:
            to_delete = set()
        else:
            to_delete = set(db_hashes) - set(git_ids)

        created = updated = skipped = failed = 0
        not_embedded = []
        for paper_id in git_ids:
            try:
                record, fulltext, chunks, vectors, problem, source_hash = load_paper_dir(data_dir / paper_id)
            except Exception as e:
                failed += 1
                self.stderr.write(self.style.ERROR(f"  ✗ {paper_id}: cannot read files ({e})"))
                continue
            if record.get("paper_id") != paper_id:
                failed += 1
                self.stderr.write(self.style.ERROR(f"  ✗ {paper_id}: paper.json has paper_id={record.get('paper_id')!r}"))
                continue
            if problem:
                not_embedded.append((paper_id, problem))

            existing_hash = db_hashes.get(paper_id)
            if existing_hash == source_hash and not opts["force"]:
                skipped += 1
                continue

            action = "update" if existing_hash is not None else "create"
            if not dry:
                try:
                    self._sync_one(paper_id, record, fulltext, chunks, vectors, source_hash)
                except Exception as e:
                    failed += 1
                    self.stderr.write(self.style.ERROR(f"  ✗ {paper_id}: {e}"))
                    continue
            created += action == "create"
            updated += action == "update"
            self.stdout.write(f"  {'would ' + action if dry else '✓ ' + action + 'd'} {paper_id}  {record.get('title', '')[:70]}")

        for paper_id in sorted(to_delete):
            if dry:
                self.stdout.write(f"  would delete: {paper_id}")
            else:
                Paper.objects.filter(pk=paper_id).delete()
                self.stdout.write(self.style.WARNING(f"  - deleted {paper_id}"))
        for paper_id in sorted(missing - to_delete):
            self.stderr.write(self.style.WARNING(f"  ? {paper_id}: not in the data repo and not in the DB"))

        if not_embedded:
            reasons = sorted({r for _, r in not_embedded})
            self.stdout.write(self.style.WARNING(
                f"  ⚠ {len(not_embedded)} paper(s) have no usable embeddings ({'; '.join(reasons)}); "
                "they are not in AI search until `./fab2make embed` is run and pushed."
            ))

        summary = (f"{'[dry run] ' if dry else ''}created {created}, updated {updated}, deleted {len(to_delete)}, "
                   f"unchanged {skipped}, failed {failed}")
        self.stdout.write(self.style.ERROR(summary) if failed else self.style.SUCCESS(summary))
        if failed:
            raise CommandError(f"{failed} paper(s) failed to sync.")

    def _sync_one(self, paper_id, record, fulltext, chunks, vectors, source_hash):
        with transaction.atomic():
            paper, _ = Paper.objects.update_or_create(
                pk=paper_id,
                defaults=dict(
                    doi=record["doi"],
                    doi_url=record.get("doi_url") or f"https://doi.org/{record['doi']}",
                    title=record.get("title") or paper_id,
                    abstract=record.get("abstract") or "",
                    publication_date=parse_date(record.get("publication_date")),
                    is_pictorial=bool(record.get("is_pictorial")),
                    has_html=bool(record.get("has_html")),
                    is_cc_license=bool(record.get("is_cc_4.0_license")),
                    teaser_image=record.get("teaser") or [],
                    image_gallery=record.get("image_gallery") or [],
                    raw_metadata=record,
                    distilled_summary=record.get("distilled_summary") or "",
                    fulltext=fulltext,
                    source_hash=source_hash,
                ),
            )
            paper.chunks.all().delete()
            if vectors is not None:
                PaperChunk.objects.bulk_create(
                    PaperChunk(
                        paper=paper,
                        chunk_type=c["chunk_type"],
                        position=c["position"],
                        content=c["content"],
                        embedding=v,
                        embedding_model=settings.OPENAI_EMBEDDING_MODEL,
                    )
                    for c, v in zip(chunks, vectors)
                )
