import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.cli import make_answers
from app.importer import convert, read_rows
from app.loader import normalize
from scripts.generate_fixtures import generate


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.source = {"evaluation_date":"2026-12-18",
            "creator_profile":{"name":"Kai","niche":"cycling","tone":"friendly","constraints":["crypto"],
                               "past_replies":["Thanks for the note!"],"reference_reply":"HIDDEN"},
            "email_thread":{"brand_name":"Pedal","subject_line":"Clips","thread_id":"b9",
                "messages":[{"message_id":"x","sender_role":"creator","sender":"Kai",
                             "timestamp":"2026-12-10T19:02:00Z","text":"Could you send the budget?"},
                            {"sender_role":"brand","from":"Lu","date":"2026-12-10T09:00:00-05:00",
                             "text":"Paid offer for a clip.","category":"HIDDEN"}]}}
        self.target = {"thread_id":"b9","category":"follow_up","priority":"normal","draft":"HIDDEN"}
        self.row = dict(prompt=json.dumps(self.source),completion=json.dumps(self.target))

    def test_file_formats(self):
        with TemporaryDirectory() as td:
            for ext in ["json","jsonl","csv"]:
                f = Path(td)/("rows."+ext)
                if ext=="csv":
                    with f.open("w",newline="") as stream:
                        writer = csv.DictWriter(stream,fieldnames=list(self.row))
                        writer.writeheader()
                        writer.writerow(self.row)
                else:
                    f.write_text(json.dumps([self.row] if ext=="json" else self.row))
                raw, labels = convert(read_rows(f))
                self.assertNotIn("HIDDEN",json.dumps(raw))
                self.assertEqual(labels["labels"], [self.target])
                self.assertEqual(raw["threads"][0]["messages"][-1]["id"],"x")
                self.assertEqual(make_answers(raw)["answers"][0]["state"],"stalled")

    def test_envelopes(self):
        for row in [{"input":self.source,"output":self.target},
                    {"messages":[{"role":"user","content":self.row["prompt"]},
                                 {"role":"assistant","content":self.row["completion"]}]},
                    {"prompt":"```json\n"+self.row["prompt"]+"\n```","target":self.target}]:
            data, labels = convert([row])
            self.assertEqual(labels["labels"],[self.target])
            self.assertEqual(data["creators"][0]["restrictions"],["crypto"])
            normalize(data)

    def test_duplicate_missing_and_bad_labels(self):
        for rows in [[self.row,self.row],[{"prompt":"not JSON"}],
                     [{"input":self.source,"output":{"thread_id":"wrong"}}]]:
            with self.assertRaisesRegex(ValueError,"Row"):
                convert(rows)

    def test_nested_creator_id(self):
        self.source["email_thread"]["creator_id"] = 127
        data, _ = convert([self.source])
        self.assertEqual(data["creators"][0]["id"], "127")
        self.assertEqual(make_answers(data)["answers"][0]["creator_id"], "127")

    def test_batch(self):
        raw, labels = generate(42)
        data, refs = convert([{"input":raw,"output":labels}])
        self.assertEqual(refs["labels"],labels["labels"])
        self.assertEqual(make_answers(data),make_answers(raw))
