from django.db import models


class DailyUsage(models.Model):
    """OpenAI usage and estimated cost, one row per (day, model)."""

    date = models.DateField(db_index=True)
    model = models.CharField(max_length=100)
    calls = models.PositiveIntegerField(default=0)
    input_tokens = models.BigIntegerField(default=0)
    cached_input_tokens = models.BigIntegerField(default=0)
    output_tokens = models.BigIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["date", "model"], name="uniq_usage_date_model")]
        ordering = ["-date", "model"]
        verbose_name_plural = "daily usage"

    def __str__(self):
        return f"{self.date} {self.model}: ${self.cost_usd:.4f}"


class IPRateBucket(models.Model):
    """Count of AI requests from one client IP in one clock hour."""

    ip = models.CharField(max_length=64)
    hour = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["ip", "hour"], name="uniq_ratebucket_ip_hour")]
        indexes = [models.Index(fields=["hour"])]
