import json
import logging

from django.utils import timezone

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Case, IntegerField, Q, When
from rest_framework import generics
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from aiquota.limits import AILimitReached, guard_ai_request

from .ai import vector_search_paper_ids
from .authentication import OptionalTokenAuthentication
from .feed import discover_order, user_profile
from .models import Paper
from .serializers import PaperSerializer

logger = logging.getLogger(__name__)

# Frontend filter key -> path inside raw_metadata
FILTER_FIELDS = {
    "domain": "raw_metadata__Domain_Tags",
    "fabrication_technique": "raw_metadata__Fabrication_Method_Tags",
    "equipment": "raw_metadata__Hardware_Tags__off_the_shelf_hardware",
}

AI_SEARCH_LIMIT = 25  # AI search returns a single page of results


def preserve_order(ids):
    return Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(ids)], output_field=IntegerField())


def apply_filters(queryset, filters_json):
    if not filters_json:
        return queryset
    try:
        filters = json.loads(filters_json)
    except (json.JSONDecodeError, TypeError):
        logger.warning("Ignoring malformed filters: %r", filters_json)
        return queryset
    for key, field_path in FILTER_FIELDS.items():
        values = filters.get(key)
        if values and isinstance(values, list):
            q = Q()
            for value in values:
                q |= Q(**{f"{field_path}__icontains": value})
            queryset = queryset.filter(q)
    return queryset


class PaperList(generics.ListAPIView):
    """List / keyword search / AI (vector) search / filter / sort papers.

    Query params:
      ids=<id>,<id>       fetch specific papers in that order (collections page)
      search=<text>       search term
      is_ai_search=true   semantic search via pgvector instead of full-text search
      sort=discover|latest|earliest|relevance
                          discover (default): without a search term, a shuffled feed
                          that favours papers matching the user's profile (papers/feed.py);
                          with a search term, the same as relevance
      seed=<str>          shuffle seed for sort=discover (the frontend sends a new one per page load)
      filters=<json>      {"domain": [...], "fabrication_technique": [...], "equipment": [...]}
    """

    renderer_classes = [JSONRenderer]
    serializer_class = PaperSerializer
    authentication_classes = [OptionalTokenAuthentication]  # profile personalizes the feed
    notice = None  # shown by the frontend, e.g. when AI search fell back to keyword search

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        if self.notice and isinstance(response.data, dict):
            response.data["notice"] = self.notice
        return response

    def get_queryset(self):
        params = self.request.query_params
        queryset = Paper.objects.all()

        ids_param = params.get("ids")
        if ids_param:
            id_list = [i.strip() for i in ids_param.split(",") if i.strip()]
            return queryset.filter(pk__in=id_list).order_by(preserve_order(id_list))

        search_term = params.get("search")
        sort_order = params.get("sort") or "discover"  # empty/missing = default shuffled feed
        is_ai_search = params.get("is_ai_search", "false").lower() == "true"
        queryset = apply_filters(queryset, params.get("filters"))

        if is_ai_search and search_term:
            try:
                guard_ai_request(self.request)
                ranked_ids = vector_search_paper_ids(search_term, papers=queryset, max_papers=AI_SEARCH_LIMIT)
            except AILimitReached as e:
                # The cap must not break search: fall back to keyword search.
                self.notice = f"{e.message} Showing keyword search results instead."
                ranked_ids = None
            except Exception:
                logger.exception("AI search failed")
                return Paper.objects.none()
            if ranked_ids is not None:
                ai_results = Paper.objects.filter(pk__in=ranked_ids)
                if sort_order in ("relevance", "discover"):
                    return ai_results.order_by(preserve_order(ranked_ids))
                if sort_order == "earliest":
                    return ai_results.order_by("publication_date")
                return ai_results.order_by("-publication_date")

        if search_term:
            vector = SearchVector(
                "title",
                "abstract",
                "raw_metadata__Domain_Tags",
                "raw_metadata__Fabrication_Method_Tags",
                "raw_metadata__author_details__surname",
                "raw_metadata__author_details__given_names",
                "raw_metadata__Hardware_Tags__off_the_shelf_hardware",
                "raw_metadata__Software_Tags__off_the_shelf_software",
                "raw_metadata__Description__version1_title",
                "raw_metadata__Description__version2_pitch",
                config="english",
            )
            query = SearchQuery(search_term, search_type="websearch", config="english")
            queryset = queryset.annotate(rank=SearchRank(vector, query)).filter(rank__gte=0.01).order_by("-rank")

        if sort_order == "discover" and not search_term:
            seed = params.get("seed") or timezone.localdate().isoformat()
            ordered_ids = discover_order(
                queryset.values_list("id", flat=True), seed, user_profile(self.request.user)
            )
            return Paper.objects.filter(pk__in=ordered_ids).order_by(preserve_order(ordered_ids))
        if sort_order == "latest":
            queryset = queryset.order_by("-publication_date", "id")
        elif sort_order == "earliest":
            queryset = queryset.order_by("publication_date", "id")
        return queryset


class PaperDetail(generics.RetrieveAPIView):
    queryset = Paper.objects.all()
    serializer_class = PaperSerializer


class FindPapersByTitleView(APIView):
    """POST {"titles": [...]} -> {title: paper_id} for titles that exist."""

    def post(self, request, *args, **kwargs):
        titles = request.data.get("titles", [])
        if not titles or not isinstance(titles, list):
            return Response({"error": "A list of titles is required."}, status=400)
        papers = Paper.objects.filter(title__in=titles).values("id", "title")
        return Response({p["title"]: p["id"] for p in papers})
