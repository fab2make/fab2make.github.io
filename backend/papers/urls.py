from django.urls import path

from .views import FindPapersByTitleView, PaperDetail, PaperList

urlpatterns = [
    path("", PaperList.as_view(), name="paper-list"),
    path("find-by-titles/", FindPapersByTitleView.as_view(), name="find-by-titles"),
    path("<str:pk>/", PaperDetail.as_view(), name="paper-detail"),
]
