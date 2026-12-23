import unittest
from datetime import datetime
from unittest.mock import patch
import post_buffer as b

DAY = "2026-12-23"
URL = b.SITE + "/digest/" + DAY + "/"
TITLE = "Physical AI Daily Digest — 23 December 2026"
DESC = "22 additions and 1 corrections across Physical AI Hub."
NOW = datetime.fromisoformat(DAY + "T20:10:00+05:30")
FEED = f"""<rss><channel><item><title>{TITLE}</title><description>{DESC}</description>
<link>{URL}</link><guid>{URL}</guid><pubDate>Wed, 23 Dec 2026 20:00:00 +0530</pubDate>
<enclosure url="{URL}cover.png" type="image/png"/></item></channel></rss>""".encode()
CHANNELS = {"linkedin":"one","instagram":"two","twitter":"three"}

class Tests(unittest.TestCase):
    def test_cutoff_and_no_backfill(self):
        self.assertIsNone(b.today_issue(NOW.replace(hour=19), FEED))
        self.assertEqual(b.today_issue(NOW, FEED), (TITLE, DESC, URL))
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
        with patch.object(b,"destinations",return_value=("org",CHANNELS)), patch.object(b,"get_public",side_effect=[FEED,TITLE.encode(),b"\x89PNG\r\n\x1a\n"]), patch.object(b,"existing",side_effect=["sent",None,"scheduled"]), patch.object(b,"upload",return_value="asset"), patch.object(b,"create",return_value="sending") as create:
            b.run("mock",NOW)
            create.assert_called_once_with("mock","instagram","two","asset",TITLE,DESC,URL)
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
    def test_x_caption_limit(self):
        self.assertLess(len(b.caption("twitter",TITLE,DESC,URL)),280)

if __name__ == "__main__":
    unittest.main()
