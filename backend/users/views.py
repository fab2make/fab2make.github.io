from django.shortcuts import render

# users/views.py
from rest_framework import generics, permissions
from .models import Profile
from .serializers import ProfileSerializer
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

class ProfileDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user.profile
    
class ToggleSavePaperView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        paper_id = request.data.get('paper_id')
        if not paper_id:
            return Response({"error": "paper_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        profile = request.user.profile
        # 从profile中获取当前的收藏列表
        saved_papers = profile.saved_papers or []

        # 判断是添加还是移除
        if paper_id in saved_papers:
            saved_papers.remove(paper_id)
        else:
            saved_papers.append(paper_id)

        # 将更新后的列表存回profile并保存
        profile.saved_papers = saved_papers
        profile.save()

        # 将最新的收藏列表返回给前端
        return Response({"saved_papers": saved_papers}, status=status.HTTP_200_OK)
