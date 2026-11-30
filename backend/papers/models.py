"""
Paper data lives in the fab2make-data repo (papers/<paper_id>/) and is mirrored
into Postgres by `manage.py sync_papers`. Never edit papers in the database
directly: the next sync will overwrite (or delete) them.
"""

from django.conf import settings
from django.db import models
from pgvector.django import HnswIndex, VectorField

from .media import resolve_media_urls


class Paper(models.Model):
    # Stable ID == folder name in data/papers/ (e.g. "3544548.3580692" for an
    # ACM paper, see pipeline/fab2make_pipeline/ids.py). Using it as the primary
    # key means rebuilding the database never breaks saved papers or URLs.
    id = models.CharField(primary_key=True, max_length=128)

    doi = models.CharField(max_length=255, unique=True, db_index=True)
    doi_url = models.URLField(max_length=512)
    title = models.CharField(max_length=512, db_index=True)
    abstract = models.TextField(blank=True, default="")
    publication_date = models.DateField(blank=True, null=True, db_index=True)
    is_pictorial = models.BooleanField(default=False)
    has_html = models.BooleanField(default=False)
    is_cc_license = models.BooleanField(default=False)

    # Figure lists with *relative* image paths ("images/Figure_1.webp"),
    # resolved to absolute URLs on read via `resolved_*` helpers.
    teaser_image = models.JSONField(default=list, blank=True)
    image_gallery = models.JSONField(default=list, blank=True)

    # Full paper.json record (minus nothing): the frontend reads most fields from here.
    raw_metadata = models.JSONField(default=dict, blank=True)

    # Short keyword-rich summary used by the Brainstorm feature (replaces the
    # old OpenAI Files API upload).
    distilled_summary = models.TextField(blank=True, default="")
    # Plain-text/markdown body of the paper, used by Agent Chat and AI Summary.
    fulltext = models.TextField(blank=True, default="")

    # sha256 of the source files in git; sync skips papers whose hash is unchanged.
    source_hash = models.CharField(max_length=64, blank=True, default="")
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-publication_date", "id"]

    def __str__(self):
        return self.title

    # --- media URL helpers ----------------------------------------------------

    def _resolve(self, value):
        return resolve_media_urls(value, self.id, settings.MEDIA_BASE_URL)

    @property
    def resolved_teaser_image(self):
        return self._resolve(self.teaser_image)

    @property
    def resolved_image_gallery(self):
        return self._resolve(self.image_gallery)

    @property
    def resolved_raw_metadata(self):
        return self._resolve(self.raw_metadata)

    @property
    def pdf_url(self):
        """Compressed PDF published in the data repo (CC-licensed papers only)."""
        pdf = (self.raw_metadata or {}).get("pdf")
        return self._resolve({"url": pdf})["url"] if pdf else None


class PaperChunk(models.Model):
    """One embedded text chunk of a paper (replaces the Pinecone index)."""

    CHUNK_TYPES = [
        ("summary", "Summary"),
        ("application", "Application"),
        ("reusable_technique", "Reusable technique"),
        ("inspirational_takeaway", "Inspirational takeaway"),
    ]

    paper = models.ForeignKey(Paper, on_delete=models.CASCADE, related_name="chunks")
    chunk_type = models.CharField(max_length=32, choices=CHUNK_TYPES)
    position = models.PositiveIntegerField(default=0)
    content = models.TextField()
    embedding = VectorField(dimensions=1536)
    embedding_model = models.CharField(max_length=64, default="text-embedding-3-small")

    class Meta:
        ordering = ["paper_id", "position"]
        indexes = [
            HnswIndex(
                name="paperchunk_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            )
        ]

    def __str__(self):
        return f"{self.paper_id}:{self.chunk_type}:{self.position}"
