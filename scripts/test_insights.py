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
        self.assertTrue(all(r.get("title") and r.get("url") for group in highlights.values() for r in group))
        # Missing Git history is not interpreted as a recent model/paper release.
        self.assertEqual(highlights["models"],[])
        self.assertEqual(highlights["papers"],[])

if __name__=="__main__":
    unittest.main()
