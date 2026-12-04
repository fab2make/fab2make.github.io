"""Check the feed's profile-option keywords (papers/feed.py) against the papers' tags.

    python manage.py feed_keywords            # per option and keyword: papers matched + sample tags
    python manage.py feed_keywords --dead     # only keywords that match no paper

Use it after editing INTERESTS / MACHINES or after adding many papers: a keyword
with 0 papers is dead, and sample tags that do not fit the option show false positives.
"""

from collections import Counter

from django.core.management.base import BaseCommand

from papers import feed
from papers.models import Paper


class Command(BaseCommand):
    help = "Show how many papers each feed keyword matches, with sample matched tags."

    def add_arguments(self, parser):
        parser.add_argument("--dead", action="store_true", help="only list keywords that match nothing")
        parser.add_argument("--samples", type=int, default=6)

    def handle(self, *args, dead=False, samples=6, **options):
        papers = []
        for (meta,) in Paper.objects.values_list("raw_metadata"):
            meta = meta or {}
            papers.append({g: [str(t).lower() for t in (get(meta) or [])] for g, get in feed.FIELDS.items()})
        total = len(papers)

        for title, table in (("Interests & Expertise", feed.INTERESTS), ("Fabrication & Focus (machines)", feed.MACHINES)):
            self.stdout.write(f"\n=== {title}")
            for option, (keywords, groups) in table.items():
                option_re = feed._pattern(keywords)
                n_option = sum(any(option_re.search(t) for g in groups for t in p[g]) for p in papers)
                if not dead:
                    self.stdout.write(f"\n{option} [{groups}]: {n_option}/{total} papers ({n_option / max(total, 1):.0%})")
                for kw in keywords:
                    kw_re = feed._pattern([kw])
                    tags, n = Counter(), 0
                    for p in papers:
                        hits = {t for g in groups for t in p[g] if kw_re.search(t)}
                        if hits:
                            n += 1
                            tags.update(hits)
                    if dead and n:
                        continue
                    label = f"{option}: " if dead else "  "
                    sample = ", ".join(t for t, _ in tags.most_common(samples))
                    self.stdout.write(f"{label}{kw!r:24} {n:4}  {sample}")
