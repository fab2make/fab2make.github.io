from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health(_request):
    """Liveness + database check. (Cloud Run reserves paths ending in "z", e.g. /healthz.)"""
    from papers.models import Paper

    try:
        return JsonResponse({"status": "ok", "papers": Paper.objects.count()})
    except Exception as e:  # report, don't crash, so the health check shows the cause
        return JsonResponse({"status": "error", "error": type(e).__name__}, status=503)


urlpatterns = [
    path("api/health/", health),
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/auth/", include("dj_rest_auth.urls")),
    path("api/auth/registration/", include("dj_rest_auth.registration.urls")),
    path("api/papers/", include("papers.urls")),
    path("api/profile/", include("users.urls")),
    path("api/chat/", include("chat.urls")),
]
