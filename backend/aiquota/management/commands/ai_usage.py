from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Sum

from aiquota.limits import spent_today, today
from aiquota.models import DailyUsage


class Command(BaseCommand):
    help = "Show OpenAI usage and estimated cost per day."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7)

    def handle(self, *args, **opts):
        days = DailyUsage.objects.values("date").annotate(cost=Sum("cost_usd"), calls=Sum("calls"))
        for row in days.order_by("-date")[: opts["days"]]:
            self.stdout.write(f"{row['date']}  ${row['cost']:.4f}  {row['calls']} calls")
            for u in DailyUsage.objects.filter(date=row["date"]):
                self.stdout.write(f"    {u.model:<24} {u.calls:>5} calls  in={u.input_tokens} "
                                  f"cached={u.cached_input_tokens} out={u.output_tokens}  ${u.cost_usd:.4f}")
        self.stdout.write(f"Today ({today()}, {settings.AI_BUDGET_TIMEZONE}): ${spent_today():.4f} of "
                          f"${settings.DAILY_LLM_BUDGET_USD:.2f}")
