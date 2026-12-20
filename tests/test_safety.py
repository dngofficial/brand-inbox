import json
import unittest
from unittest.mock import patch
import os

from app.cli import make_answers
from app.service import ROOT
from app.llm import ChatProvider
from scripts.evaluate import evaluate


class RegressionTests(unittest.TestCase):
    def test_ambiguous_and_deferred(self):
        data = json.loads((ROOT/"data/holdout_inputs.json").read_text(encoding="utf-8"))
        rows = {a["thread_id"]:a for a in make_answers(data)["answers"]}
        self.assertEqual(rows["h-24"]["state"],"uncertain")
        self.assertIsNone(rows["h-24"]["deal_terms"]["budget"])
        self.assertEqual(rows["h-29"]["state"],"waiting")
        self.assertFalse(rows["h-29"]["drafted_reply"]["body"])

    def test_evaluation(self):
        report = evaluate(ROOT/"examples/holdout_answers.json",ROOT/"data/holdout_labels.json",
                          ROOT/"data/holdout_inputs.json")
        self.assertEqual(report,json.loads((ROOT/"examples/holdout_metrics.json").read_text(encoding="utf-8")))
        self.assertFalse(report["missing_ids"])
        self.assertEqual(report["abstention"]["missed_ids"],[])

    @patch.dict(os.environ, {"ADAPTION_API_KEY":"local-test"}, clear=True)
    def test_no_leak_or_request_on_bad_batch(self):
        data = json.loads((ROOT/"data/demo.json").read_text(encoding="utf-8"))
        data["threads"][-1]["messages"][0]["body"] = None
        with patch.object(ChatProvider,"request") as request, self.assertRaises(ValueError):
            make_answers(data,"adaption")
        request.assert_not_called()
