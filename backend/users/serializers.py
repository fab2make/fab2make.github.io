# users/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Profile

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']

class ProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    # 明确blog_presets是一个JSON字段（字典），并且不是只读的
    blog_presets = serializers.JSONField()
    class Meta:
        model = Profile
        fields = ['user', 'preferred_name', 'interests', 'machines', 'blog_presets', 'saved_papers']