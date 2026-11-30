"""
One-off migration for user data from the old Render database.

The old Paper table used integer primary keys, so users' saved_papers lists
contain integers. The new schema keys papers by their stable paper ID
(e.g. "3544548.3580692"). This command rewrites every Profile.saved_papers
list using the old DB's id -> doi_url mapping.

  python manage.py remap_saved_papers --old-db-url "postgres://...render..."
  python manage.py remap_saved_papers --mapping-csv old_papers.csv   # columns: id,doi_url

Run it AFTER importing auth_user / users_profile rows into the new database.
"""

import csv

from django.core.management.base import BaseCommand, CommandError

from papers.models import Paper
from users.models import Profile


class Command(BaseCommand):
    help = "Convert Profile.saved_papers from old integer IDs to new paper IDs."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--old-db-url", help="Connection URL of the OLD database (reads papers_paper).")
        group.add_argument("--mapping-csv", help="CSV exported from the old papers_paper table with columns id,doi_url.")
        parser.add_argument("--dry-run", action="store_true")

    def _load_mapping(self, opts):
        if opts["mapping_csv"]:
            with open(opts["mapping_csv"], newline="", encoding="utf-8") as f:
                return {int(r["id"]): r["doi_url"] for r in csv.DictReader(f)}
        import psycopg

        with psycopg.connect(opts["old_db_url"]) as conn:
            rows = conn.execute("SELECT id, doi_url FROM papers_paper").fetchall()
        return {int(i): url for i, url in rows}

    def handle(self, *args, **opts):
        old_id_to_doi_url = self._load_mapping(opts)
        doi_url_to_new_id = {u.lower(): pid for pid, u in Paper.objects.values_list("id", "doi_url")}
        if not doi_url_to_new_id:
            raise CommandError("No papers in the new database. Run sync_papers first.")

        changed = unmatched = 0
        for profile in Profile.objects.all():
            new_list, dirty = [], False
            for item in profile.saved_papers or []:
                if isinstance(item, int) or (isinstance(item, str) and item.isdigit()):
                    doi_url = old_id_to_doi_url.get(int(item), "")
                    new_id = doi_url_to_new_id.get(doi_url.lower())
                    dirty = True
                    if new_id:
                        new_list.append(new_id)
                    else:
                        unmatched += 1
                else:
                    new_list.append(item)
            if dirty:
                changed += 1
                self.stdout.write(f"  {profile.user}: {profile.saved_papers} -> {new_list}")
                if not opts["dry_run"]:
                    profile.saved_papers = list(dict.fromkeys(new_list))
                    profile.save(update_fields=["saved_papers"])

        self.stdout.write(self.style.SUCCESS(f"Profiles updated: {changed}; unmatched saved items dropped: {unmatched}"))
