from django.db import models

# Create your models here.
# users/models.py
from django.db import models
from django.contrib.auth.models import User

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    preferred_name = models.CharField(max_length=100, blank=True)
    interests = models.JSONField(default=list, blank=True)
    # interest_description = models.TextField(blank=True)
    machines = models.JSONField(default=list, blank=True)
    # selected_focus = models.JSONField(default=list, blank=True)
    saved_papers = models.JSONField(default=list, blank=True)

        
    blog_presets = models.JSONField(default=dict, blank=True) # 用一个JSONField来存储用户的博客预设列表

    
    def __str__(self):
        return f"{self.user.username}'s Profile"