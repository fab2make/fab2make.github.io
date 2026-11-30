# users/signals.py
from django.db.models.signals import post_save
from django.contrib.auth.models import User
from django.dispatch import receiver
from .models import Profile

@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    """
    当一个User对象被创建时，自动创建关联的Profile。
    当User对象被保存时，确保Profile也存在。
    """
    if created:
        Profile.objects.create(user=instance)
    # 确保已存在的用户也有profile（用于数据补救）
    instance.profile.save()