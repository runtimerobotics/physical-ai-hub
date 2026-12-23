"""Offline regression tests. No webhook calls or remote images."""
import io
import json
import unittest
from datetime import datetime
from unittest.mock import patch

import post_discord as post


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.date = datetime(2026, 12, 20, tzinfo=post.IST)
        self.data = {}
        for mocker in (
            patch.object(post, "load", side_effect=lambda sha, path: self.data.get(path) if sha == "new" else None),
            patch.object(post, "hiring", return_value=[]),
            patch.object(post, "made", return_value=self.date),
            patch.object(post.urllib.request, "urlopen", side_effect=AssertionError("unexpected network call")),
        ):
            mocker.start()
            self.addCleanup(mocker.stop)

    def test_empty(self):
        self.assertEqual(post.sections("old", "new"), [])

    def test_blog_only(self):
        self.data["data/blogs.json"] = [{"slug": "example", "title": "A new article"}]
        found = post.sections("old", "new")
        text = post.payload(found, self.date)[1]["content"]
        self.assertIn("Learn & Blogs", text)
        self.assertIn(post.SITE + "blog-example.html", text)
        self.assertNotIn("Industry", text)
        self.assertTrue(post.picture(found, self.date).startswith(b"\x89PNG"))

    def test_all_groups_and_splitting(self):
        self.data = {
            "data/timeline.json": [{"id": "test", "category": "software", "title": "A milestone"},
                                   {"id": "deal", "category": "funding", "title": "Investment"}],
            "data/papers.json": {"papers": [{"url": f"https://example.org/{i}", "title": "🤖" * 90, "year": 2026}
                                            for i in range(30)]},
            "data/learn.json": {"items": [{"category": "framework", "topic": "simulation", "title": "Tool", "url": "https://example.org/tool"},
                                         {"category": "project", "title": "Build", "url": "https://example.org/build"}]},
            "data/events.json": {"events": [{"name": "Talk", "start": "2027-02-01", "end": "2027-02-02",
                                             "place": "Kochi", "url": "https://example.org/talk"}]},
        }
        with patch.object(post, "news_items", return_value=[{"title": "Story", "url": "https://example.org/news"}]):
            found = post.sections("old", "new")
        messages = post.payload(found, self.date)
        text = "\n".join(m["content"] for m in messages)
        for heading, _ in post.GROUPS:
            self.assertIn(heading, text)
        self.assertEqual(text.count("example.org/tool"), 1)
        self.assertEqual(text.count("🤖" * 90), 30)
        self.assertIn("(continued)", text)
        for message in messages:
            self.assertLessEqual(len(message["content"].encode("utf-16-le")) // 2, post.LIMIT)
            self.assertEqual(message["allowed_mentions"], {"parse": []})

    def test_catalogue_technology(self):
        for file, label in (("hardware", "Compute"), ("sensors", "Sensor"), ("actuators", "Motor")):
            self.data[f"data/{file}.json"] = {"products": [{"id":file, "name":label, "maker":"Maker"}]}
        found = post.sections("old", "new")
        self.assertEqual([r[0] for r in found], ["Hardware & compute", "Sensors", "Actuators"])
        text = "\n".join(x["content"] for x in post.payload(found, self.date))
        self.assertEqual(text.count("🤖 Technology"), 1)
        for file in ("hardware", "sensors", "actuators"):
            self.assertIn(post.SITE + f"hardware-{file}.html", text)
        with patch.object(post, "load", side_effect=lambda sha, path: {"products":[{"id":"same", "name":sha}]}):
            self.assertEqual(post.added("old", "new", "data/sensors.json", "products", lambda x:x["id"]), [])

    def test_existing_url_repair_is_not_new(self):
        old = {"papers": [{"title": "Same paper", "url": "https://example.org/old"}]}
        new = {"papers": [{"title": "Same paper", "url": "https://example.org/new"}]}
        with patch.object(post, "load", side_effect=lambda sha, path: old if sha == "old" else new):
            self.assertEqual(post.added("old", "new", "data/papers.json", "papers", lambda x:x["url"]), [])

    def test_news_dates(self):
        items = [{"date": f"2026-12-{day}", "title": str(day), "url": f"https://example.org/{day}"} for day in (18, 19, 20)]
        with patch.object(post, "made", side_effect=[self.date.replace(day=19), self.date]), \
                patch.object(post.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps({"items": items}).encode())):
            self.assertEqual(post.news_items("old", "new"), [items[1]])


if __name__ == "__main__":
    unittest.main()
