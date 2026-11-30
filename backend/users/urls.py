# users/urls.py
from django.urls import path
from .views import ProfileDetailView, ToggleSavePaperView # 导入新视图


urlpatterns = [
    path('', ProfileDetailView.as_view(), name='user-profile'),
    path('toggle-save/', ToggleSavePaperView.as_view(), name='toggle-save-paper'),

]