import hashlib
import json
import unittest
from collections import Counter
from copy import deepcopy

from app.cli import make_answers
from app.importer import ingest, read_rows
from app.providers import FixtureProvider
from app.service import ROOT, analyze_inbox
from scripts.build_passes import merge, overlap
from scripts.evaluate import evaluate, load

DATA = ROOT / "data"


def bundle(name):
    return tuple(load(DATA / name / (file + ".json")) for file in ("inputs", "labels", "audit"))


class SecondExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs, cls.labels, cls.audit = bundle("pass2")
        cls.answers = {a["thread_id"]: a for a in load(DATA/"pass2/answers.json")["answers"]}

    def answer(self, row):
        return self.answers[self.inputs["threads"][row - 1]["id"]]

    def test_rebuild_source_and_audit(self):
        source = DATA / "pass2/source.json"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        self.assertEqual(digest, "96f7e59896ca1ba156e7b679bc94a76b239684dd059f70dba39d779bee2594ba")
        inputs, labels, audit = ingest(read_rows(source), provenance=self.audit["provenance"])
        self.assertEqual((inputs, labels, dict(audit, sha256=digest)), (self.inputs, self.labels, self.audit))
        self.assertEqual(audit["status_counts"], {"repaired": 200})
        self.assertEqual(audit["categories"], dict(paid_opportunity=86, decline=39, needs_review=30,
                                                  gifting=24, follow_up=16, spam=5))
        self.assertEqual(audit["changes"]["renamed reused thread ID and remapped reference"], 38)
        self.assertEqual(audit["changes"]["renamed conflicting creator ID"], 41)
        self.assertEqual(audit["changes"]["excluded answer fields embedded in thread"], 20)
        self.assertEqual([a["row"] for a in audit["rows"] if
                          "completion: discarded export preamble" in a["changes"]], [46, 148])
        self.assertEqual(labels["labels"][45]["reference_deal_terms"]["budget"], "$2,000")
        self.assertEqual(labels["labels"][147]["reference_deal_terms"]["timeline"], "6-month contract")
        self.assertTrue(all("reference_reply" in l and "reference_deal_terms" in l for l in labels["labels"]))
        text = json.dumps(inputs)
        for forbidden in ('"category":', '"priority":', '"labels":', 'reference_deal_terms',
                          'reference_reply', 'Step 1 — Compare', 'Input Data:'):
            self.assertNotIn(forbidden, text)

    def test_reject_unrecognized_wrappers_and_conflicting_sibling_labels(self):
        raw = load(DATA / "pass2/source.json")[0]
        bad = dict(raw, enhanced_completion='Choose either answer\n{"labels":[]}\n{}')
        conflict = dict(raw, enhanced_completion={"labels": {"priority":"normal", "category":"spam",
                           "reference_reply":"Maybe"}, "reference_reply":"Yes"})
        missing = deepcopy(raw)
        src = json.loads(raw["enhanced_prompt"])
        src["creators"][0]["name"] = None
        missing["enhanced_prompt"] = src
        data, _, audit = ingest([bad, conflict, missing, raw])
        self.assertEqual(audit["status_counts"], {"rejected":3, "repaired":1})
        self.assertIn("Conflicting", audit["rows"][1]["reason"])
        self.assertEqual(data["threads"][0]["id"], self.inputs["threads"][0]["id"])

    def test_combined_sources_only_used_for_display(self):
        both = merge([bundle("adaption"), bundle("pass2")])
        self.assertEqual(both, bundle("combined"))
        inputs, labels, audit = both
        self.assertEqual(len(audit["shared_creator_names"]), 21)
        self.assertFalse(audit["possible_duplicates"] or audit["exact_conversations"])
        self.assertEqual(len(set(t["id"] for t in inputs["threads"])), 399)
        self.assertEqual(Counter(r["batch"] for r in inputs["sources"].values()), {1:199, 2:200})
        self.assertEqual(set(inputs["sources"]), {r["thread_id"] for r in labels["labels"]})
        items = analyze_inbox(DATA / "combined/inputs.json", FixtureProvider())["items"]
        self.assertTrue(all(r["source"] == inputs["sources"][r["thread"]["id"]] for r in items))
        bare = dict(inputs)
        del bare["sources"]
        self.assertEqual(make_answers(bare), load(DATA/"combined/answers.json"))

    def test_overlap_and_fresh_cases(self):
        both = load(DATA / "combined/inputs.json")
        fresh = load(DATA / "check2/inputs.json")
        result = overlap(both, fresh)
        for key in ("exact_conversations", "possible_duplicates", "shared_creator_names"):
            self.assertFalse(result[key])
        self.assertFalse({t["brand"].casefold() for t in both["threads"]} &
                         {t["brand"].casefold() for t in fresh["threads"]})
        with self.assertRaisesRegex(ValueError, "duplicate conversations"):
            merge([bundle("pass2"), bundle("pass2")])
        one = dict(creators=[], threads=[dict(id="a", messages=[dict(role="brand",
            body="We need two videos by the end of this week for a radio show in Canada")])])
        other = deepcopy(one)
        other["threads"][0]["id"] = "b"
        other["threads"][0]["messages"][0]["body"] += " please"
        self.assertEqual(len(overlap(one, other)["possible_duplicates"]), 1)

    def test_cross_file_id_collisions_keep_the_original_profiles_separate(self):
        raw = load(DATA / "pass2/source.json")[0]
        changed = deepcopy(raw)
        src = json.loads(raw["enhanced_prompt"])
        src["creators"][0]["name"] = "New Creator"
        src["threads"][0]["messages"][0]["body"] = "Could we ask for an entirely new campaign?"
        changed["enhanced_prompt"] = src
        first, second = ingest([raw]), ingest([changed])
        data, refs, report = merge([first, second])
        t1, t2 = data["threads"]
        self.assertNotEqual(t1["id"], t2["id"])
        self.assertNotEqual(t1["creator_id"], t2["creator_id"])
        self.assertEqual(t2["creator_id"], data["creators"][1]["id"])
        self.assertEqual(t2["id"], refs["labels"][1]["thread_id"])
        self.assertEqual(report["sources"][t2["id"]], dict(batch=2, row=1))
        self.assertEqual(len(report["remapped_ids"]), 2)
        self.assertEqual(second[0]["threads"][0]["id"], t1["id"])

    def test_history_and_compensation(self):
        fee = self.answer(53)["compensation"]
        self.assertEqual((fee["offer"]["amount"], fee["required_total"], fee["shortfall"]),
                         ("250", "2000", "1750"))
        self.assertTrue(fee["opportunity"])
        self.assertNotRegex(self.answer(53)["drafted_reply"]["body"], r"\d|\$")
        self.assertEqual(self.answer(63)["compensation"]["status"], "verify_scope")
        for i in (63, 142):
            self.assertFalse(self.answer(i)["compensation"]["opportunity"])
        self.assertFalse(self.answer(142)["drafted_reply"]["body"])
        self.assertEqual(self.answer(105)["state"], "stalled")
        self.assertEqual(self.answer(117)["state"], "open")
        self.assertFalse(self.answer(117)["drafted_reply"]["body"])
        self.assertEqual(self.answer(129)["category"], "follow_up")
        self.assertIn("raw files", self.answer(129)["drafted_reply"]["body"])
        for ref in self.labels["labels"]:
            if ref["category"] == "spam":
                self.assertFalse(self.answers[ref["thread_id"]]["drafted_reply"]["body"])

    def test_replay_and_metrics(self):
        for folder in ("pass2", "check2", "combined"):
            with self.subTest(folder=folder):
                base = DATA / folder
                inputs = base / "inputs.json"
                self.assertEqual(make_answers(load(inputs)), load(base/"answers.json"))
                reviews = base/"reviews.json" if folder != "combined" else None
                scores = evaluate(base/"answers.json", base/"labels.json", inputs, reviews)
                self.assertEqual(scores, load(base/"metrics.json"))
                self.assertEqual(scores["expected"], scores["matched"])
                self.assertEqual(scores["supported_categories"], 6 if folder == "pass2" else 7)
        base = DATA / "pass2"
        first = evaluate(base/"baseline_answers.json", base/"labels.json", base/"inputs.json")
        self.assertEqual(first, load(base/"baseline_metrics.json"))
