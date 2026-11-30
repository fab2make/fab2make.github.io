from rest_framework import serializers

from .models import Paper


class PaperSerializer(serializers.ModelSerializer):
    """Same response shape as the old API, with image URLs resolved to MEDIA_BASE_URL."""

    teaser_image = serializers.SerializerMethodField()
    image_gallery = serializers.SerializerMethodField()
    raw_metadata = serializers.SerializerMethodField()
    pdf_url = serializers.SerializerMethodField()

    class Meta:
        model = Paper
        fields = [
            "id",
            "doi_url",
            "title",
            "image_gallery",
            "teaser_image",
            "is_pictorial",
            "has_html",
            "is_cc_license",
            "pdf_url",
            "raw_metadata",
        ]

    def get_teaser_image(self, obj):
        return obj.resolved_teaser_image

    def get_image_gallery(self, obj):
        return obj.resolved_image_gallery

    def get_pdf_url(self, obj):
        return obj.pdf_url

    def get_raw_metadata(self, obj):
        meta = obj.resolved_raw_metadata
        if isinstance(meta, dict):
            meta.pop("Figure_Summaries", None)  # large; only needed server-side
        return meta
