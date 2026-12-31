"""Offline tests for the morning report. No account, application or browser required."""
from datetime import timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from campaign_links import campaign, save
import daily_report as dr
import dashboard
import report_ga4 as ga


class Reports(unittest.TestCase):
    def setUp(self):
        old = Path.cwd()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, old)
        os.chdir(folder.name)
        self.product = dict(id="shelf-slip", enabled=True, name="Shelf Slip",
                            source="PRIVATE_SOURCE", publicUrl="https://shop.example/tour")
        self.cfg = {"timezone": "UTC", "brand": "Illustration", "products": [self.product]}
        self.day = dr.today(self.cfg)[0]
        self.record = campaign(self.cfg, self.product["id"], str(self.day))
        self.key = self.record["campaignId"]
        self.base = dr.RUNS/str(self.day)/"shelf-slip"
        self.channel = "instagram_company"
        dr.LOCAL.mkdir()

    def add_ga(self):
        self.product.update(ga4PropertyId="12345", ga4StreamId="12345678")

    def fixture(self):
        d = str(self.day).replace("-", "")
        dims = (d, self.key, self.key, "instagram", "social", "company-reel")
        reports = []
        entries = [((d,), (42, 18, 75)), (dims, (12, 7)), ((d,), (2,)), (dims, (1,)),
                   (("days30",), (24, 20))]
        for (fields, metrics), (values, counts) in zip(ga.SPECS, entries):
            reports.append({
                "dimensionHeaders": [{"name": k} for k in (fields or ("dateRange",))],
                "metricHeaders": [{"name": k} for k in metrics], "rowCount": 1,
                "metadata": {"timeZone": "UTC"},
                "rows": [{"dimensionValues": [{"value": v} for v in values],
                          "metricValues": [{"value": str(v)} for v in counts]}]})
        return {"reports": reports}

    def test_registered_plans_do_not_imply_posts_or_traffic(self):
        save(self.record, self.base/"campaign-links.json")
        path, data = dashboard.build(self.cfg)
        item = data["items"][0]
        self.assertEqual(item["source"], "No source")
        self.assertFalse(item["daily"])
        post = item["campaigns"][self.key]
        self.assertFalse(post["posted"])
        self.assertFalse(post["checked"])
        self.assertEqual(len(post["links"]), 6)
        (self.base/"captions").mkdir()
        for place, link in self.record["links"].items():
            (self.base/"captions"/(place+".txt")).write_text("PRIVATE_DRAFT\n"+link+"\n#Example")
        self.cfg["brand"] = "</script><img src=invalid>"
        path, data = dashboard.build(self.cfg)
        self.assertTrue(data["items"][0]["campaigns"][self.key]["checked"])
        for value in ("PRIVATE_SOURCE", "PRIVATE_DRAFT", "</script><img", "__REPORT_JSON__"):
            self.assertNotIn(value, path.read_text(encoding="utf-8"))

    def test_manual_confirmation_is_reversible_and_does_not_post(self):
        save(self.record, self.base/"campaign-links.json")
        def mark(day):
            dr.mark(self.cfg, "shelf-slip", self.key, self.channel, day)
        mark(str(self.day))
        mark(str(self.day))
        self.assertEqual(dr.report(self.cfg)["items"][0]["campaigns"][self.key]["posted"],
                         {self.channel: str(self.day)})
        with self.assertRaises(ValueError):
            mark(str(self.day+timedelta(days=1)))
        with self.assertRaises(ValueError):
            dr.mark(self.cfg, "shelf-slip", "../other", self.channel, str(self.day))
        mark(None)
        self.assertFalse(dr.report(self.cfg)["items"][0]["campaigns"][self.key]["posted"])

    def test_ga_scopes_and_fields(self):
        self.add_ga()
        session = Mock()
        session.post.return_value.status_code = 200
        session.post.return_value.json.return_value = self.fixture()
        response = ga.fetch(session, self.product, self.day)
        self.assertEqual(ga.SCOPE, "https://www.googleapis.com/auth/analytics.readonly")
        self.assertEqual(session.post.call_args.args[0],
                         "https://analyticsdata.googleapis.com/v1beta/properties/12345:batchRunReports")
        reports = session.post.call_args.kwargs["json"]["requests"]
        self.assertEqual(len(reports), 5)
        for request in reports:
            f = request["dimensionFilter"]["andGroup"]["expressions"]
            self.assertEqual(f[:2], [ga.filter_for("hostName", "shop.example"),
                                     ga.filter_for("streamId", "12345678")])
        self.assertEqual(response["daily"][0]["sessions"], 42)
        self.assertEqual(response["placements"][0]["sessions"], 12)
        self.assertEqual(response["placements"][0]["signups"], 1)
        self.assertEqual(response["placements"][0]["placement"], self.channel)
        self.assertEqual(response["users"]["30"], {"active": 24, "new": 20})

    def test_mismatches_and_partial_reports(self):
        self.add_ga()
        for n in (1, 2, 3, 4, 5):
            batch = self.fixture()
            batch["reports"][1]["rows"][0]["dimensionValues"][n]["value"] = "UNEXPECTED"
            data = ga.unpack(self.product, self.day, batch)
            self.assertNotIn("UNEXPECTED", json.dumps(data))
            self.assertEqual(data["skipped"], 1)
        for bad in ({"rowCount": 3}, {"metadata": {"dataLossFromOtherRow": True}},
                    {"metadata": {"samplingMetadatas": [{}]}}, {"metricHeaders": []}):
            batch = self.fixture()
            batch["reports"][0].update(bad)
            with self.assertRaises(ValueError):
                ga.unpack(self.product, self.day, batch)
        self.assertIsNone(ga.parse_id("reel-shelf-slip-20270229-01", "shelf-slip"))
        self.assertIsNone(ga.parse_id(self.key, "shelf"))
        self.assertIsNone(ga.parse_id(self.key[:-2]+"00", "shelf-slip"))

    def test_traffic_without_a_brief_and_last_good_cache(self):
        self.add_ga()
        session = Mock()
        session.post.return_value.status_code = 200
        session.post.return_value.json.return_value = self.fixture()
        self.assertEqual(dr.sync(self.cfg, session), 0)
        p = dr.report(self.cfg)["items"][0]
        self.assertTrue(p["campaigns"][self.key]["observed"])
        self.assertFalse(p["campaigns"][self.key]["posted"])
        self.assertFalse(p["campaigns"][self.key]["links"])
        before = dr.analytics_path("shelf-slip").read_bytes()
        session.post.side_effect = RuntimeError("PRIVATE_ERROR")
        self.assertEqual(dr.sync(self.cfg, session), 1)
        self.assertEqual(dr.analytics_path("shelf-slip").read_bytes(), before)
        self.assertNotIn("PRIVATE_ERROR", dr.status_path("shelf-slip").read_text())
        self.assertEqual(dr.report(self.cfg)["items"][0]["error"], "RuntimeError")
        self.product["ga4PropertyId"] = "8642"
        self.assertEqual(dr.report(self.cfg)["items"][0]["daily"], [])

    def test_placement_milestones_are_independent_from_ga_and_property_totals(self):
        path = dr.LOCAL/"placements.csv"
        header = "date,product,campaign,placement,registrations,activations\n"
        both = f"{self.day},shelf-slip,{self.key},instagram_company,3,2\n"
        partial = f"{self.day},shelf-slip,{self.key},linkedin_company,,0\n"
        path.write_text(header + both + partial)
        item = dr.report(self.cfg)["items"][0]
        self.assertFalse(item["campaigns"][self.key]["posted"])
        self.assertEqual(item["daily"], [])
        self.assertNotIn("sessions", item["placements"][0])
        self.add_ga()
        session = Mock()
        session.post.return_value.status_code = 200
        session.post.return_value.json.return_value = self.fixture()
        self.assertEqual(dr.sync(self.cfg, session), 0)
        item = dr.report(self.cfg)["items"][0]
        rows = {r["placement"]: r for r in item["placements"]}
        self.assertEqual(len(item["placements"]), 2)
        measured = rows[self.channel]
        self.assertEqual([measured[k] for k in ("sessions", "signups", "registrations", "activations")],
                         [12, 1, 3, 2])
        self.assertNotIn("registrations", item["daily"][0])
        self.assertNotIn("registrations", rows["linkedin_company"])
        self.assertEqual(rows["linkedin_company"]["activations"], 0)
        for invalid in (header + both + both, header + both.replace(",3,2", ",3,-1"),
                        header.replace("activations", "sessions") + both):
            path.write_text(invalid)
            with self.assertRaises(ValueError):
                dr.report(self.cfg)

    def test_csv_sources_are_exact_and_unique(self):
        path = dr.LOCAL/"usage.csv"
        header = "date,product,sessions,engaged,registrations,requests\n"
        record = f"{self.day},shelf-slip,9,4,2,780\n"
        path.write_text(header + record)
        (dr.LOCAL/"placements.csv").write_text("date,product,campaign,placement,sessions\n" +
                  f"{self.day},shelf-slip,{self.key},instagram_company,7\n")
        self.assertEqual(dr.report(self.cfg)["items"][0]["daily"][0]["registrations"], 2)
        self.assertEqual(dr.report(self.cfg)["items"][0]["placements"][0]["sessions"], 7)
        for invalid in (header+record+record, header+record.replace(",9,", ",1,"),
                        header+record.replace("780", "-42"), "date,product,email\n"):
            path.write_text(invalid)
            with self.assertRaises(ValueError):
                dr.report(self.cfg)
        path.write_text(header + record)
        self.add_ga()
        with self.assertRaises(ValueError):
            dr.report(self.cfg)

    def test_no_unapproved_refresh_or_sample_data_in_real_report(self):
        with patch.object(dr, "sync", return_value=0) as sync:
            dashboard.morning(self.cfg, True)
            sync.assert_not_called()
            self.cfg["dashboard"] = {"syncOnMorningCheck": True}
            dashboard.morning(self.cfg, False)
            sync.assert_not_called()
            dashboard.morning(self.cfg, True)
            sync.assert_called_once()
        self.assertTrue(dashboard.demo()["demo"])
        self.assertFalse(dr.report(self.cfg)["demo"])
        self.assertFalse(dr.report(self.cfg)["items"][0]["campaigns"])

    def test_overlapping_sources_blocked(self):
        self.add_ga()
        other = dict(self.product, id="another")
        self.cfg["products"].append(other)
        with self.assertRaises(ValueError):
            dr.report(self.cfg)
        other["ga4StreamId"] = "1111"
        self.assertEqual(len(dr.report(self.cfg)["items"]), 2)
        other["ga4PropertyId"] = "https://bad.example/"
        with self.assertRaises(ValueError):
            dr.report(self.cfg)


if __name__ == "__main__":
    unittest.main()
