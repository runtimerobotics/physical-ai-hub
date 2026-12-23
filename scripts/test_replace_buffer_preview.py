import unittest
from unittest.mock import patch
from datetime import datetime
import replace_buffer_preview as r
import post_buffer as b

URL = b.SITE + "/digest/" + r.DAY + "/"
OLD = {"id":"old","status":"draft","text":b.PREVIEW_MARKER+"\n"+URL,"allowedActions":["deletePost"]}
NEW = {"id":"new","status":"draft","text":r.NEW_MARKER+"\n"+URL,"allowedActions":["deletePost"]}

class ReplacementTests(unittest.TestCase):
    def test_classify_guards(self):
        self.assertEqual(r.classify([OLD,NEW]), ([OLD],[NEW]))
        for entries in [[], [OLD,OLD], [dict(OLD,allowedActions=[])], [dict(OLD,text="unrecognized")]]:
            with self.assertRaises(RuntimeError):
                r.classify(entries)
    def test_create_draft_only(self):
        with patch.object(b,"query",return_value={"createPost":{"post":{"id":"new","status":"draft"}}}) as q:
            self.assertEqual(r.create("token","channel","instagram","asset","Title","2 additions and 1 correction across Physical AI Hub.",URL,[("News","Story")]),"new")
            inp=q.call_args.args[2]["input"]
            self.assertTrue(inp["saveToDraft"])
            self.assertEqual(inp["mode"],"addToQueue")
            self.assertNotIn("correction",inp["text"])
            self.assertTrue(inp["text"].startswith(r.NEW_MARKER))
    def test_replacement_verify_before_delete(self):
        from test_post_buffer import PNG
        with patch.object(b,"preview_issue",return_value=("title","desc",URL,[("News","story")])), patch.object(b,"destinations",return_value=("org",{"linkedin":"channel"})), patch.object(r,"drafts",side_effect=[[OLD],[OLD],[OLD,NEW],[NEW]]), patch.object(b,"get_public",return_value=PNG(1200,630)), patch.object(b,"upload",return_value="asset"), patch.object(r,"create",return_value="new"), patch.object(b,"query",return_value={"deletePost":{"id":"old"}}) as q:
            r.replace("token",datetime.now(b.IST))
            self.assertEqual(q.call_args.args[2],{"input":{"id":"old"}})
    def test_failed_create_keeps_original(self):
        from test_post_buffer import PNG
        with patch.object(b,"preview_issue",return_value=("title","desc",URL,[("News","story")])), patch.object(b,"destinations",return_value=("org",{"linkedin":"channel"})), patch.object(r,"drafts",return_value=[OLD]), patch.object(b,"get_public",return_value=PNG(1200,630)), patch.object(b,"upload",return_value="asset"), patch.object(r,"create",side_effect=RuntimeError("not created")), patch.object(b,"query") as q:
            with self.assertRaises(RuntimeError):
                r.replace("token",datetime.now(b.IST))
            q.assert_not_called()
if __name__=="__main__": unittest.main()
