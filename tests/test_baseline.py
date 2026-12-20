import unittest
from unittest.mock import patch
from datetime import date
from app.contracts import Creator, Message, Thread
from app.providers import FixtureProvider, AdaptionProvider
from app.service import analyze_inbox


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.rows = analyze_inbox(dataset="data/demo.json", provider=FixtureProvider())["items"]
        self.results = {row["result"]["thread_id"]: row["result"] for row in self.rows}

    def test_categories(self):
        expected = {
            "demo-1": "paid_opportunity", "demo-2": "gifting", "demo-3": "follow_up",
            "demo-4": "negotiation", "demo-5": "spam", "demo-6": "decline",
            "demo-7": "needs_review",
        }
        self.assertEqual({key: result["category"] for key, result in self.results.items()}, expected)

    def test_priorities(self):
        ranks = {"high": 0, "normal": 1, "low": 2}
        actual = [ranks[row["result"]["priority"]] for row in self.rows]
        self.assertEqual(actual, sorted(actual))

    def test_draft_only(self):
        self.assertTrue(all(r["needs_review"] for r in self.results.values()))
        self.assertFalse(self.results["demo-5"]["draft_body"])
        self.assertNotIn("$", self.results["demo-1"]["draft_body"])
        self.assertNotIn("I accept", self.results["demo-7"]["draft_body"])

    def test_recent_creator_message_does_not_trigger_followup(self):
        thread = Thread("recent", "Brand", "Campaign", (
            Message("Maya", "creator", "Thanks for reaching out!", date(2026, 12, 17)),
        ))
        result = FixtureProvider().analyze(Creator("Maya", "", ""), thread, date(2026, 12, 18))
        self.assertEqual(result.category, "needs_review")
        self.assertFalse(result.draft_body)

    @patch.dict('os.environ', {'ADAPTION_API_KEY': ''})
    def test_sponsor_not_faked(self):
        thread = Thread("test", "Brand", "Campaign", (
            Message("Brand", "brand", "Hi", date(2026, 12, 18)),
        ))
        with self.assertRaisesRegex(ValueError, 'ADAPTION_API_KEY'):
            AdaptionProvider().analyze(Creator("Maya", "", ""), thread, date(2026, 12, 18))


if __name__ == "__main__":
    unittest.main()
