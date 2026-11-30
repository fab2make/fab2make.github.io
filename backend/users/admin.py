from django.contrib import admin

# Register your models here.
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import Profile

# 1. 定义一个Profile的内联类
class ProfileInline(admin.StackedInline):
    """
    定义一个内联表单，用于在User编辑页内显示和编辑Profile。
    StackedInline会以块状表单显示，比TabularInline更适合字段较多的Profile。
    """
    model = Profile
    can_delete = False # 我们不希望通过这里删除Profile
    verbose_name_plural = 'User Profile'
    fk_name = 'user'

# 2. 定义一个新的User管理类，它继承自Django的基础UserAdmin
class CustomUserAdmin(BaseUserAdmin):
    """
    将Profile内联表单嵌入到User管理页面中。
    """
    inlines = (ProfileInline,)

    # 你可以在这里自定义User列表页显示的内容
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff')
    
    # 如果你想让Profile的字段也能在User列表页被搜索，会需要更复杂的设置
    # 但在详情页编辑已经足够方便

# 3. 重新注册User模型，但这次使用我们自定义的管理类
# 首先，我们需要先“注销”Django默认的UserAdmin
admin.site.unregister(User)
# 然后，用我们自己的CustomUserAdmin来注册User
admin.site.register(User, CustomUserAdmin)
