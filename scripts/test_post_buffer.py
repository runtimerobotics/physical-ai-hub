import unittest
import struct
from datetime import datetime
from unittest.mock import patch
import post_buffer as b
import build_digest as d

DAY = "2026-12-23"
URL = b.SITE + "/digest/" + DAY + "/"
TITLE = "Physical AI Daily Digest — 23 December 2026"
DESC = "22 additions and 1 correction across Physical AI Hub."
HIGHLIGHTS = [("Models", "Test model title"), ("Papers", "Test paper title")]
NOW = datetime.fromisoformat(DAY + "T20:10:00+05:30")
FEED = f"""<rss xmlns:hub="https://physicalaihub.in/rss/digest"><channel><item><title>{TITLE}</title><description>{DESC}</description>
<link>{URL}</link><guid>{URL}</guid><pubDate>Wed, 23 Dec 2026 20:00:00 +0530</pubDate>
<hub:headline category="Models">Test model title</hub:headline><hub:headline category="Papers">Test paper title</hub:headline>
<enclosure url="{URL}cover.png" type="image/png"/><hub:portrait url="{URL}cover-instagram.png" type="image/png"/></item></channel></rss>""".encode()
PNG = lambda w,h: b"\x89PNG\r\n\x1a\n" + struct.pack(">I",13) + b"IHDR" + struct.pack(">II",w,h)
CHANNELS = {"linkedin":"one","instagram":"two","twitter":"three"}

class Tests(unittest.TestCase):
    def test_cutoff_and_no_backfill(self):
        self.assertIsNone(b.today_issue(NOW.replace(hour=19), FEED))
        self.assertEqual(b.today_issue(NOW, FEED), (TITLE, DESC, URL, HIGHLIGHTS))
        self.assertIsNone(b.today_issue(NOW.replace(day=24), FEED))
    def test_invalid_feed(self):
        with self.assertRaises(RuntimeError):
            b.today_issue(NOW, FEED.replace(b"cover.png", b"other.png"))
    def test_duplicate_pagination(self):
        first = {"posts":{"edges":[],"pageInfo":{"hasNextPage":True,"endCursor":"cursor"}}}
        second = {"posts":{"edges":[{"node":{"text":URL,"status":"error"}}],"pageInfo":{"hasNextPage":False,"endCursor":None}}}
        with patch.object(b,"query",side_effect=[first,second]):
            self.assertEqual(b.existing("mock","org","one",NOW,URL),"error")
    def test_publish_only_missing(self):
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"get_public",side_effect=[FEED,TITLE.encode(),PNG(1080,1350)]), patch.object(b,"existing",side_effect=["sent",None,"scheduled"]), patch.object(b,"upload",return_value="asset"), patch.object(b,"create",return_value="sending") as create:
            b.run("mock",NOW)
            create.assert_called_once_with("mock","instagram","two","asset",TITLE,DESC,URL,HIGHLIGHTS)
    def test_platform_correct_image(self):
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"get_public",side_effect=[FEED,TITLE.encode(),PNG(1200,630),PNG(1080,1350)]) as fetch, patch.object(b,"existing",return_value=None), patch.object(b,"upload",side_effect=["wide","tall"]) as upload, patch.object(b,"create",return_value="sending") as create:
            b.run("mock",NOW)
            self.assertEqual(upload.call_count,2)
            self.assertEqual([c.args[3] for c in create.call_args_list],["wide","tall","wide"])
            self.assertIn(URL+"cover-instagram.png",[c.args[0] for c in fetch.call_args_list])
    def test_invalid_portrait_blocks_publish(self):
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"get_public",side_effect=[FEED,TITLE.encode(),PNG(1200,630),PNG(1200,630)]), patch.object(b,"existing",return_value=None), patch.object(b,"upload") as upload, patch.object(b,"create") as create:
            with self.assertRaises(RuntimeError):
                b.run("mock",NOW)
            upload.assert_not_called()
            create.assert_not_called()

    def test_all_duplicates_do_not_upload(self):
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"get_public",side_effect=[FEED,TITLE.encode()]), patch.object(b,"existing",return_value="sent"), patch.object(b,"upload") as upload, patch.object(b,"create") as create:
            b.run("mock",NOW)
            upload.assert_not_called()
            create.assert_not_called()
    def test_preflight_never_posts(self):
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"existing",return_value=None), patch.object(b,"upload") as upload, patch.object(b,"create") as create:
            b.run("mock",NOW,check_only=True)
            upload.assert_not_called()
            create.assert_not_called()
    def test_ambiguous_destination(self):
        with patch.object(b,"query",side_effect=[{"account":{"organizations":[{"id":"org"}]}},{"channels":[{"id":"a","service":"linkedin"},{"id":"b","service":"linkedin"}]}]):
            with self.assertRaises(RuntimeError):
                b.destinations("mock")
    def test_headlines_in_captions(self):
        for platform in b.TARGETS:
            text = b.caption(platform, TITLE, DESC, URL, HIGHLIGHTS)
            self.assertIn("Test model title", text)
            self.assertIn(URL, text)
        long = [("Papers", "Very long title " * 40)]
        text = b.caption("twitter", TITLE, DESC, URL, long)
        self.assertIn("…", text)
        self.assertIn(URL, text)
        self.assertLess(len(text), 280)

    def test_selection_deduplicates_and_prioritizes(self):
        rows = [
            {"category":"Timeline","title":"Maker launches ExampleBot","significance":3},
            {"category":"Robots","title":"ExampleBot"},
            {"category":"Funding","title":"Startup announces funding"},
            {"category":"Papers","title":"Paper A"},
            {"category":"Papers","title":"Paper B"},
        ]
        result = d.headlines(rows, [])
        self.assertEqual(result[0], ("Timeline", "Maker launches ExampleBot"))
        self.assertNotIn(("Robots", "ExampleBot"), result)
        self.assertIn(("Funding", "Startup announces funding"), result)
        self.assertEqual(d.count_summary([1], [1]), "1 addition and 1 correction across Physical AI Hub.")

    def test_manual_catalogue_commit_in_digest(self):
        commits = ("aaa\troot\t2026-12-22T10:00:00+05:30\tDaily update old\n"
                   "bbb\taaa\t2026-12-23T18:28:00+05:30\tBuild catalogue\n"
                   "ccc\tbbb\t2026-12-23T19:00:00+05:30\tCode changes\n"
                   "ddd\tccc\t2026-12-23T20:01:00+05:30\tDaily update next")
        def git(*args):
            return "bbb\n" if "--" in args else commits
        with patch.object(d,"git",side_effect=git), patch.object(d,"changes",return_value=([{"title":"entry"}],[])) as change:
            issues=list(d.issues())
        self.assertEqual([str(x[0]) for x in issues],["2026-12-24","2026-12-23","2026-12-22"])
        self.assertEqual(issues[1][3],["bbb"])
        change.assert_any_call("aaa","bbb")

    def test_catalogue_digest(self):
        product = {"id":"a", "name":"Example compute", "checked":"2026-12-22", "summary":"Board"}
        new = {"id":"b", "name":"Example sensor", "checked":"2026-12-23", "summary":"Sensor"}
        def records(sha, file, key, identity):
            if file == "hardware":
                return {"a":dict(product, checked="2026-12-23") if sha == "new" else product}
            if file == "sensors":
                return {"b":new} if sha == "new" else {}
            return {}
        with patch.object(d,"records",side_effect=records), patch.object(d,"boards",return_value=set()):
            rows, fixes = d.changes("old", "new")
        self.assertEqual(fixes, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], d.SITE + "hardware-b.html")
        self.assertEqual(d.headlines(rows, fixes), [("Sensors","Example sensor")])
        out = d.issue_body(NOW.date(), TITLE, DESC, URL, True, rows, fixes,
                           d.headlines(rows, fixes), ["a"*40])
        self.assertIn('id="technology"', out)
        self.assertIn(d.SITE + "hardware-b.html", out)
        for platform in b.TARGETS:
            self.assertIn("Example sensor", b.caption(platform,TITLE,DESC,URL,d.headlines(rows,fixes)))

    def test_editorial_article_groups_and_links(self):
        rows = [{"category":"Papers","title":"Example paper","url":"https://example.org/paper","summary":"Explanation."},
                {"category":"Models","title":"Example model","url":"https://example.org/model","summary":"Model description."}]
        fixes = [{"category":"Robots","title":"Obsolete robot","url":"https://example.org/old","summary":"Old summary","fields":["removed"]}]
        out = d.issue_body(NOW.date(), TITLE, DESC, URL, True, rows, fixes,
                           d.headlines(rows, fixes), ["a"*40], older=NOW.date().replace(day=22))
        self.assertIn('id="research"', out)
        self.assertIn('href="#research"', out)
        self.assertIn('id="corrections"', out)
        self.assertNotIn('id="industry"', out)
        self.assertEqual(out.count('class="digest-bullet-title"'),3)
        self.assertIn('href="https://example.org/paper"', out)
        self.assertNotIn('https://example.org/old', out)
        self.assertIn('Removed from the directory.', out)
        self.assertIn('href="../2026-12-22/"', out)
        card = d.archive_card(NOW.date(), TITLE, DESC, True, d.headlines(rows, fixes), True)
        self.assertIn('digest-featured', card)
        self.assertIn('2026-12-23/cover.png', card)

    def test_headline_feed_required(self):
        with self.assertRaises(RuntimeError):
            b.today_issue(NOW, FEED.replace(b"hub:headline", b"ignored"))

    def test_preview_markup(self):
        rows = [{"category":cat,"title":name,"url":"https://example.org","summary":""} for cat,name in HIGHLIGHTS]
        body = d.issue_body(NOW.date(), TITLE, DESC, URL, False, rows, [], HIGHLIGHTS, ["a"*40])
        markup = f'<link rel="canonical" href="{URL}"><meta name="description" content="{DESC}">' + body
        with patch.object(b,"get_public",return_value=markup.encode()):
            self.assertEqual(b.preview_issue(NOW.replace(hour=15), DAY),(TITLE,DESC,URL,HIGHLIGHTS))
            with self.assertRaises(RuntimeError):
                b.preview_issue(NOW,DAY)

    def test_draft_never_uses_share_now(self):
        for service in b.TARGETS:
            with patch.object(b,"query",return_value={"createPost":{"post":{"id":"post","status":"draft"}}}) as query:
                self.assertEqual(b.create("mock",service,"channel","asset",TITLE,DESC,URL,HIGHLIGHTS,preview=True),"draft")
                inp = query.call_args.args[2]["input"]
                self.assertTrue(inp["saveToDraft"])
                self.assertEqual(inp["mode"],"addToQueue")
                self.assertTrue(inp["text"].startswith(b.PREVIEW_MARKER))
        with patch.object(b,"query",return_value={"createPost":{"post":{"id":"post","status":"scheduled"}}}):
            with self.assertRaises(RuntimeError):
                b.create("mock","linkedin","channel","asset",TITLE,DESC,URL,HIGHLIGHTS,preview=True)

    def test_preview_dedup_keeps_final_publication(self):
        response = {"posts":{"edges":[{"node":{"text":b.PREVIEW_MARKER+" "+URL,"status":"draft"}}],
                            "pageInfo":{"hasNextPage":False,"endCursor":None}}}
        with patch.object(b,"query",return_value=response):
            self.assertIsNone(b.existing("mock","org","one",NOW,URL))
            self.assertEqual(b.existing("mock","org","one",NOW,URL,preview=True),"draft")
        response["posts"]["edges"][0]["node"]["status"]="scheduled"
        with patch.object(b,"query",return_value=response):
            self.assertEqual(b.existing("mock","org","one",NOW,URL),"scheduled")

    def test_social_hides_maintenance(self):
        for platform in b.TARGETS:
            text = b.caption(platform, TITLE, DESC, URL, HIGHLIGHTS + [("Correction", "Removed robot")])
            self.assertNotIn("correction", text.lower())
            self.assertNotIn("Removed robot", text)
        only = FEED.replace(DESC.encode(), b"0 additions and 1 correction across Physical AI Hub.")
        with patch.object(b, "destinations", return_value=("org", CHANNELS)), patch.object(b, "get_public", return_value=only), patch.object(b, "create") as create, patch.object(b, "upload") as upload:
            b.run("mock", NOW)
            create.assert_not_called()
            upload.assert_not_called()

    def test_url_repair_is_correction_not_addition(self):
        old = {"https://old.example": {"title":"Same paper","url":"https://old.example"}}
        new = {"https://new.example": {"title":"Same paper","url":"https://new.example"}}
        def records(sha, file, *args):
            return (old if sha == "old" else new) if file == "papers" else {}
        with patch.object(d,"records",side_effect=records), patch.object(d,"boards",return_value=set()):
            rows, fixes = d.changes("old","new")
            self.assertEqual(rows, [])
            self.assertEqual(len(fixes), 1)
            self.assertEqual(fixes[0]["fields"], ["url"])

    def test_x_caption_limit(self):
        self.assertLess(len(b.caption("twitter",TITLE,DESC,URL,HIGHLIGHTS)),280)

if __name__ == "__main__":
    unittest.main()
