"""Daily OpenAI spend cap and per-IP limits for AI features.

- Every OpenAI call made through papers.ai records its tokens and estimated cost
  in DailyUsage (per-model prices in settings.LLM_PRICES_PER_MILLION).
- Before every call, ensure_budget() raises AILimitReached once today's total
  reaches settings.DAILY_LLM_BUDGET_USD.
- AI endpoints call guard_ai_request(request) first, which also enforces
  settings.AI_REQUESTS_PER_IP_PER_HOUR.
Browsing and keyword search never call OpenAI, so they are never limited.
"""

import logging
import random
from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException

from .models import DailyUsage, IPRateBucket

logger = logging.getLogger(__name__)

BUDGET_MESSAGE = "AI features have reached today's limit. Please try again tomorrow."
RATE_MESSAGE = "You've made a lot of AI requests in the last hour. Please try again in a little while."
LONG_CONTEXT_TOKENS = 272_000  # OpenAI bills inputs above this at long-context rates


class AILimitReached(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "ai_limit"

    def __init__(self, message: str, kind: str):
        super().__init__({"error": message, "code": f"ai_{kind}_limit"})
        self.message = message
        self.kind = kind


def today():
    return timezone.now().astimezone(ZoneInfo(settings.AI_BUDGET_TIMEZONE)).date()


def spent_today() -> Decimal:
    return DailyUsage.objects.filter(date=today()).aggregate(s=Sum("cost_usd"))["s"] or Decimal(0)


def ensure_budget():
    if spent_today() >= Decimal(str(settings.DAILY_LLM_BUDGET_USD)):
        logger.warning("Daily LLM budget of $%s reached; refusing AI call.", settings.DAILY_LLM_BUDGET_USD)
        raise AILimitReached(BUDGET_MESSAGE, "daily")


def estimate_cost(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> Decimal:
    prices = settings.LLM_PRICES_PER_MILLION.get(model)
    if prices is None:
        # Unknown model: charge the most expensive known rates so the cap stays safe.
        logger.warning("No price configured for model %r; using the highest known prices.", model)
        prices = max(settings.LLM_PRICES_PER_MILLION.values(), key=lambda p: p["output"])
    long = input_tokens > LONG_CONTEXT_TOKENS and "long" in prices
    p = prices["long"] if long else prices
    uncached = max(input_tokens - cached_tokens, 0)
    cost = (
        uncached * p["input"]
        + cached_tokens * p.get("cached_input", p["input"])
        + output_tokens * p.get("output", 0)
    ) / 1_000_000
    return Decimal(str(round(cost, 6)))


def record_usage(model: str, input_tokens: int = 0, cached_tokens: int = 0, output_tokens: int = 0):
    """Add one call's usage to today's row for that model. Never raises."""
    try:
        cost = estimate_cost(model, input_tokens, cached_tokens, output_tokens)
        values = dict(
            calls=F("calls") + 1,
            input_tokens=F("input_tokens") + input_tokens,
            cached_input_tokens=F("cached_input_tokens") + cached_tokens,
            output_tokens=F("output_tokens") + output_tokens,
            cost_usd=F("cost_usd") + cost,
        )
        day = today()
        if not DailyUsage.objects.filter(date=day, model=model).update(**values):
            try:
                with transaction.atomic():
                    DailyUsage.objects.create(
                        date=day, model=model, calls=1, input_tokens=input_tokens,
                        cached_input_tokens=cached_tokens, output_tokens=output_tokens, cost_usd=cost,
                    )
            except IntegrityError:  # another request created the row first
                DailyUsage.objects.filter(date=day, model=model).update(**values)
        logger.info("LLM usage %s in=%d cached=%d out=%d cost=$%s", model, input_tokens, cached_tokens,
                    output_tokens, cost)
    except Exception:
        logger.exception("Failed to record LLM usage")


def record_response_usage(model: str, usage):
    """Record usage from a Responses API or Embeddings API `usage` object."""
    if usage is None:
        return
    if hasattr(usage, "output_tokens"):  # Responses API
        details = getattr(usage, "input_tokens_details", None)
        cached = getattr(details, "cached_tokens", 0) or 0
        record_usage(model, usage.input_tokens or 0, cached, usage.output_tokens or 0)
    else:  # Embeddings API
        record_usage(model, getattr(usage, "prompt_tokens", 0) or 0)


def client_ip(request) -> str:
    """Client IP behind Cloud Run's front end, which appends it to X-Forwarded-For."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    trusted = settings.NUM_TRUSTED_PROXIES
    if hops and trusted:
        return hops[-min(trusted, len(hops))]
    return request.META.get("REMOTE_ADDR", "unknown")


def check_ip_rate(request):
    limit = settings.AI_REQUESTS_PER_IP_PER_HOUR
    if not limit:
        return
    ip = client_ip(request)
    hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    bucket, _ = IPRateBucket.objects.get_or_create(ip=ip, hour=hour)
    if bucket.count >= limit:
        logger.warning("AI rate limit reached for %s (%d/hour)", ip, limit)
        raise AILimitReached(RATE_MESSAGE, "rate")
    IPRateBucket.objects.filter(pk=bucket.pk).update(count=F("count") + 1)
    if random.random() < 0.02:  # occasional cleanup of old buckets
        IPRateBucket.objects.filter(hour__lt=hour - timedelta(days=2)).delete()


def guard_ai_request(request):
    """Call at the start of every AI endpoint. Raises AILimitReached (HTTP 429)."""
    ensure_budget()
    check_ip_rate(request)
