import json

from django.contrib import admin
from django.utils.html import format_html

from .models import Paper, PaperChunk


def _pretty(value):
    return format_html(
        '<pre style="white-space: pre-wrap; max-height: 500px; overflow-y: auto;">{}</pre>',
        json.dumps(value, indent=2, ensure_ascii=False),
    )


@admin.register(Paper)
class PaperAdmin(admin.ModelAdmin):
    """Read-only view: papers are managed in git (data/papers) and synced in."""

    list_display = ("id", "title", "publication_date", "is_pictorial", "has_html", "is_cc_license", "synced_at")
    list_filter = ("is_pictorial", "has_html", "is_cc_license")
    search_fields = ("id", "title", "abstract", "doi")
    readonly_fields = [f.name for f in Paper._meta.fields if f.name not in ("raw_metadata", "teaser_image", "image_gallery")] + [
        "pretty_raw_metadata",
    ]
    exclude = ("raw_metadata", "teaser_image", "image_gallery")

    @admin.display(description="raw_metadata")
    def pretty_raw_metadata(self, obj):
        return _pretty(obj.raw_metadata)

    def has_add_permission(self, request):
        return False


@admin.register(PaperChunk)
class PaperChunkAdmin(admin.ModelAdmin):
    list_display = ("paper", "chunk_type", "position")
    list_filter = ("chunk_type",)
    search_fields = ("paper__id", "content")
    exclude = ("embedding",)
    readonly_fields = ("paper", "chunk_type", "position", "content", "embedding_model")

    def has_add_permission(self, request):
        return False
