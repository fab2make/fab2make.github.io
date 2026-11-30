from django.contrib import admin

from .models import DailyUsage, IPRateBucket


@admin.register(DailyUsage)
class DailyUsageAdmin(admin.ModelAdmin):
    list_display = ("date", "model", "calls", "input_tokens", "cached_input_tokens", "output_tokens", "cost_usd")
    list_filter = ("model",)
    date_hierarchy = "date"


@admin.register(IPRateBucket)
class IPRateBucketAdmin(admin.ModelAdmin):
    list_display = ("hour", "ip", "count")
    ordering = ("-hour",)
