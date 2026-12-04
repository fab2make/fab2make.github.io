"""Tests for the default feed (papers/feed.py) and its use in the paper list."""

import statistics

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from users.models import Profile

from . import feed
from .models import Paper

N_TEXTILE = 15
N_OTHER = 45


def make_paper(i, domain, method):
    return Paper.objects.create(
        id=f"0000000.{i:07d}",
        doi=f"10.1145/0000000.{i:07d}",
        doi_url=f"https://doi.org/10.1145/0000000.{i:07d}",
        title=f"Paper {i} about {domain}",
        abstract="An abstract.",
        publication_date=f"20{10 + i % 15}-01-01",
        raw_metadata={
            "Domain_Tags": [domain],
            "Fabrication_Method_Tags": [method],
            "Hardware_Tags": {"off_the_shelf_hardware": []},
            "Material_Tags": [],
        },
    )


class FeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for i in range(N_TEXTILE):
            make_paper(i, "Smart Textiles", "Machine Knitting")
        for i in range(N_TEXTILE, N_TEXTILE + N_OTHER):
            make_paper(i, "Shape-Changing Interfaces", "3D Printing")
        cls.textile_ids = {f"0000000.{i:07d}" for i in range(N_TEXTILE)}
        cls.user = User.objects.create_user("maker", "maker@example.com", "pw-123456789")
        Profile.objects.update_or_create(user=cls.user, defaults={"interests": ["Textile"], "machines": []})
        cls.token = Token.objects.create(user=cls.user)

    def setUp(self):
        feed._tag_cache.clear()
        self.client = APIClient()

    def all_ids(self):
        return list(Paper.objects.values_list("id", flat=True))

    def test_same_seed_same_order_and_new_seed_new_order(self):
        ids = self.all_ids()
        self.assertEqual(feed.discover_order(ids, "abc"), feed.discover_order(ids, "abc"))
        self.assertNotEqual(feed.discover_order(ids, "abc"), feed.discover_order(ids, "xyz"))
        self.assertEqual(sorted(feed.discover_order(ids, "abc")), sorted(ids))

    def test_profile_option_matches_tag_text_not_exact_words(self):
        profile = Profile.objects.get(user=self.user)
        counts = feed.profile_match_counts(profile, self.all_ids())
        self.assertEqual(set(counts), self.textile_ids)  # "Textile" ~ "Smart Textiles"

    def test_profile_matches_rank_higher_but_others_still_appear(self):
        profile = Profile.objects.get(user=self.user)
        ids = self.all_ids()
        matched_share, others_on_top = [], []
        for seed in range(30):
            top = feed.discover_order(ids, str(seed), profile)[:15]
            matched_share.append(sum(pid in self.textile_ids for pid in top) / 15)
            others_on_top.append(any(pid not in self.textile_ids for pid in top))
        baseline = N_TEXTILE / (N_TEXTILE + N_OTHER)  # 25% for a uniform shuffle
        self.assertGreater(statistics.mean(matched_share), baseline + 0.2)
        self.assertGreater(statistics.mean(others_on_top), 0.5)

    def test_api_pages_are_consistent_for_one_seed(self):
        first = self.client.get("/api/papers/", {"sort": "discover", "seed": "s1"}).json()
        second = self.client.get(first["next"]).json()
        third = self.client.get(second["next"]).json()
        seen = [p["id"] for page in (first, second, third) for p in page["results"]]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), set(self.all_ids()))

    def test_default_sort_is_discover(self):
        a = [p["id"] for p in self.client.get("/api/papers/", {"seed": "a"}).json()["results"]]
        b = [p["id"] for p in self.client.get("/api/papers/", {"seed": "b"}).json()["results"]]
        self.assertNotEqual(a, b)

    def test_logged_in_feed_is_personalized(self):
        def matched(token=None):
            client = APIClient()
            if token:
                client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
            share = []
            for seed in range(10):
                top = client.get("/api/papers/", {"seed": str(seed)}).json()["results"][:15]
                share.append(sum(p["id"] in self.textile_ids for p in top) / 15)
            return statistics.mean(share)

        self.assertGreater(matched(self.token.key), matched() + 0.15)

    def test_invalid_token_is_treated_as_anonymous(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(self.client.get("/api/papers/").status_code, 200)

    def test_search_with_discover_sort_uses_relevance(self):
        r = self.client.get("/api/papers/", {"search": "textiles", "sort": "discover", "seed": "q"}).json()
        self.assertEqual(r["count"], N_TEXTILE)

    def test_empty_sort_param_is_the_default_feed(self):
        a = self.client.get("/api/papers/", {"sort": "", "seed": "a"}).json()
        b = self.client.get("/api/papers/", {"sort": "", "seed": "b"}).json()
        self.assertEqual(a["count"], N_TEXTILE + N_OTHER)
        self.assertNotEqual([p["id"] for p in a["results"]], [p["id"] for p in b["results"]])

    def test_keywords_match_at_word_start_only(self):
        rules = feed._rules(Profile(interests=["Textile"], machines=["CNC"]))
        textile, cnc = (pattern for pattern, _ in rules)
        self.assertTrue(textile.search("cotton fabric"))
        self.assertFalse(textile.search("robotic fabrication"))
        self.assertTrue(cnc.search("shopbot cnc router"))
        self.assertFalse(cnc.search("long-arm cnc sewing machine"))
