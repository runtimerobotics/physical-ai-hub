"""Regression checks for derived views: attribution, currencies and joins."""
import unittest
import build_insights as insights

class InsightsTest(unittest.TestCase):
    def test_currency_and_completion(self):
        self.assertEqual(insights.usd_amount({"currency":"USD","amount":100}),100)
        self.assertEqual(insights.usd_amount({"currency":"USD","amount":100,"completed":False}),0)
        self.assertEqual(insights.usd_amount({"currency":"EUR","amount":100}),0)
        self.assertEqual(insights.usd_amount({"currency":"EUR","amount":100,"usd_equivalent":110}),0)
        self.assertEqual(insights.usd_amount({"currency":"EUR","amount":100,"usd_equivalent":110,"usd_source":"https://example.org"}),110)
        self.assertEqual(insights.usd_amount({"currency":"USD","amount":None}),0)
        self.assertEqual(insights.deal_amount({"currency":"JPY","amount":1000000,"display_amount":"¥1 million"}),"¥1 million")
        self.assertEqual(insights.deal_amount({"amount":None}),"Undisclosed")

    def test_exact_company_associations(self):
        companies=[{"name":"ABB Robotics","timeline_org":"ABB","country":"Switzerland"},{"name":"Other","country":"USA"}]
        self.assertTrue(insights.exact_org("ABB", companies[0]))
        self.assertFalse(insights.exact_org("ABB Research", companies[0]))
        self.assertEqual(insights.deal_country({"organizations":["ABB"]},companies),"Switzerland")
        self.assertEqual(insights.deal_country({"organizations":["ABB","Other"]},companies),"Unattributed")
        self.assertEqual(insights.deal_country({"organizations":["ABB","Unknown"]},companies),"Unattributed")

    def test_profile_slugs_unique(self):
        companies=insights.load("companies")["companies"]
        paths=[insights.profile_path(c["name"]) for c in companies]
        self.assertEqual(len(paths),len(set(paths)))
        self.assertEqual(insights.profile_path("Company (A & B)"),"company-company-a-b.html")

    def test_home_data_uses_real_counts_and_links(self):
        counts, highlights=insights.home_content([])
        self.assertEqual(counts["robots"],len(insights.load("robots")["robots"]))
        self.assertEqual(counts["models"],len(insights.load("models")["models"]))
        self.assertEqual(counts["funding"],sum(t["category"]=="funding" for t in insights.load("timeline")))
        self.assertEqual(counts["jobs"],sum(c["open"] for c in insights.load("jobs")["companies"]))
        self.assertTrue(all(r.get("title") and r.get("url") for group in highlights.values() for r in group))
        self.assertEqual(len(highlights["today"]),3)
        self.assertTrue(highlights["robot"][0]["credit"])
        # Missing Git history is not interpreted as a recent model/paper release.
        self.assertEqual(highlights["models"],[])
        self.assertEqual(highlights["papers"],[])

    def test_top_stories(self):
        entry=lambda i,date,category,significance=1:dict(id=i,date=date,date_precision="day",title=i,summary=i,category=category,significance=significance,tags=["humanoid"])
        rows=insights.top_stories([entry("old","2026-01-01","robot",3),entry("a","2026-12-20","funding",2),entry("b","2026-12-19","funding",2),
                                   entry("c","2026-12-18","event"),entry("d","2026-12-20","robot")])
        self.assertEqual([r["title"] for r in rows],["a","d","c"])
        self.assertEqual(len({r["scene"] for r in rows}),3)

    def test_news_stories(self):
        item=lambda title,source,date="2026-12-25": dict(title=title,source=source,date=date,summary="s",url="https://example.org/"+title.replace(" ","-"))
        news=[item("Old robot story","D","2026-12-20"),item("Unitree deploys humanoid robots at car parts factory","A"),
              item("Unitree humanoid robots join car parts factory","B"),item("Surgical robot cleared","A"),item("Quarterly phone sales","C"),
              item("New drone robot maps mines","B","2026-12-24"),item("Warehouse robot fleet expands","C","2026-12-23")]
        day=insights.datetime(2026,12,25).date()
        rows=insights.news_stories(news,day)
        self.assertEqual([r["title"] for r in rows],[news[1]["title"],news[5]["title"],news[6]["title"]])
        self.assertEqual(len({r["scene"] for r in rows}),3)
        self.assertEqual(insights.news_stories(news[:3],day),[])

    def test_home_jobs_are_robot_roles_from_different_companies(self):
        job=lambda title,company,posted: dict(title=title,company=company,posted=posted)
        jobs=[job("Senior General Ledger Accountant","A","2026-12-05"),job("Talent Partner","B","2026-12-04"),job("Controls Engineer","A","2026-12-03"),
              job("ML Engineer","A","2026-12-02"),job("Robot Technician","B","2026-12-01"),job("Undated Engineer","C","")]
        self.assertEqual([j["title"] for j in insights.home_jobs(jobs)],["Controls Engineer","Robot Technician"])

    def test_spotlight_needs_a_licensed_photo(self):
        robot=dict(name="X",maker="M",summary="s",image="https://example.org/press.jpg",timeline=None)
        self.assertEqual(insights.robot_spotlight([robot],[],insights.datetime(2026,1,1)),[])

if __name__=="__main__":
    unittest.main()
