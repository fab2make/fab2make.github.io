from django.urls import path

from .views import AssistantChatView, BrainstormView, ChatView, GenerateBlogView

urlpatterns = [
    path("chat/", ChatView.as_view(), name="chat"),
    path("generate-blog/", GenerateBlogView.as_view(), name="generate-blog"),
    path("assistant/", AssistantChatView.as_view(), name="assistant-chat"),
    path("brainstorm/", BrainstormView.as_view(), name="brainstorm"),
]
