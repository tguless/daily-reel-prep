"""Offline link and draft checks for the handoff."""
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

from campaign_links import campaign, check_caption, save


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.item = {"id": "shelf", "enabled": True,
                     "publicUrl": "https://store.example/tools?plan=one%20day&view=1#demo"}
        self.settings = {"products": [self.item]}

    def make(self):
        return campaign(self.settings, "shelf", "2027-01-03", 2)

    def test_same_post_six_distinct_placements(self):
        data = self.make()
        self.assertEqual(data["campaignId"], "reel-shelf-20270103-02")
        self.assertEqual(len(set(data["links"].values())), 6)
        for placement, link in data["links"].items():
            platform, owner = placement.split("_")
            u = urlsplit(link)
            self.assertEqual(u.fragment, "demo")
            self.assertTrue(u.query.startswith("plan=one%20day&view=1&"))
            q = parse_qs(u.query)
            self.assertEqual(q["utm_campaign"], [data["campaignId"]])
            self.assertEqual(q["utm_id"], q["utm_campaign"])
            self.assertEqual(q["utm_source"], [platform])
            self.assertEqual(q["utm_medium"], ["social"])
            self.assertEqual(q["utm_content"], [owner + "-reel"])

    def test_no_disabled_or_ambiguous_destinations(self):
        for link in ("https://localhost/x", "https://127.0.0.1/", "https://[::1]/",
                     "https://shelf.internal/", "https://shop.example/?token=value",
                     "http://store.example/", "https://user:private@store.example/",
                     "https://store.example/?UTM_source=existing", "https://store.example/?gclid=prior"):
            self.item["publicUrl"] = link
            with self.assertRaises(ValueError):
                self.make()
        self.item["publicUrl"] = "https://store.example/"
        self.item["enabled"] = False
        with self.assertRaises(ValueError):
            self.make()
        with self.assertRaises(ValueError):
            campaign(self.settings, "../shelf", "2027-01-03")
        with self.assertRaises(ValueError):
            campaign(self.settings, "shelf", "2027-02-29")

    def test_revisions_and_placement_checks(self):
        data = self.make()
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp, "campaign-links.json")
            save(data, file)
            save(data, file)
            with self.assertRaises(ValueError):
                save(campaign(self.settings, "shelf", "2027-01-03", 3), file)
            cap = Path(tmp, "draft.txt")
            assigned = data["links"]["instagram_personal"]
            draft = "Example\n\n" + assigned + "\n#Example #Tools #Demo\n"
            cap.write_text(draft, encoding="utf-8")
            check_caption(data, "instagram_personal", cap)
            for wrong in (draft + assigned, draft.replace(assigned, "https://store.example/"),
                          draft.replace(assigned, data["links"]["instagram_company"])):
                cap.write_text(wrong, encoding="utf-8")
                with self.assertRaises(ValueError):
                    check_caption(data, "instagram_personal", cap)


if __name__ == "__main__":
    unittest.main()
