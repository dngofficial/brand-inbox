import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.cli import make_answers
from app.importer import ingest, read_rows
from app.service import ROOT


class ExportTests(unittest.TestCase):
    def test_strict_cli_preserves_existing_outputs_and_source(self):
        with TemporaryDirectory() as td:
            source,inputs,labels,audit=[Path(td)/f"{k}.json" for k in ("source","inputs","labels","audit")]
            specimen=json.loads((ROOT/"examples/import_sample.jsonl").read_text(encoding="utf-8"))
            source.write_text(json.dumps([specimen,{"prompt":"unstructured"}]))
            original=source.read_bytes()
            inputs.write_text("before")
            cmd=[sys.executable,"-m","app.importer",str(source),"--output",str(inputs),
                 "--labels",str(labels),"--report",str(audit)]
            result=subprocess.run(cmd+["--strict"],cwd=ROOT,capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(json.loads(audit.read_text(encoding="utf-8"))["status_counts"]["rejected"],1)
            self.assertEqual(inputs.read_text(encoding="utf-8"),"before")
            self.assertFalse(labels.exists())
            attempted=subprocess.run(cmd[:-1]+[str(source)],cwd=ROOT,capture_output=True)
            self.assertNotEqual(attempted.returncode,0)
            self.assertEqual(source.read_bytes(),original)

    def test_wrapped_labels_and_unsupported_role(self):
        specimen=json.loads((ROOT/"examples/import_sample.jsonl").read_text(encoding="utf-8"))
        specimen["completion"]={"labels":json.dumps([specimen["completion"]])}
        invalid=json.loads(json.dumps(specimen))
        t=invalid["input"]["thread"]
        t["messages"][0]["role"]="system"
        with TemporaryDirectory() as td:
            path=Path(td)/"nested.json"
            path.write_text(json.dumps({"rows":json.dumps([invalid,specimen])}))
            data,labels,audit=ingest(read_rows(path))
        self.assertEqual(len(data["threads"]),1)
        self.assertEqual(len(labels["labels"]),1)
        self.assertIn("role",audit["rows"][0]["reason"])

    def test_pass_one(self):
        path = ROOT/"data/adaption/source.json"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "2dff593eb574fc821a53952d88610b2ffbf998aad4bf8de2147f8e83ef5ffbf0")
        inputs,refs,audit = ingest(read_rows(path))
        self.assertEqual(audit["records"],203)
        self.assertEqual([r["row"] for r in audit["rows"] if r["status"]=="rejected"],[6,39,51,175])
        self.assertEqual(audit["evaluation_dates"],108)
        self.assertEqual(audit["categories"]["negotiation"],170)
        self.assertEqual(audit["threads"],199)
        self.assertNotIn("reference_reply",json.dumps(inputs))
        self.assertNotIn("reference_deal_terms",json.dumps(inputs))
        self.assertIsNone(inputs["as_of"])
        by_id={t["id"]:t for t in inputs["threads"]}
        self.assertEqual(set(by_id),{r["thread_id"] for r in refs["labels"]})
        creators={c["id"]:c for c in inputs["creators"]}
        for row in audit["rows"]:
            if row["status"]=="rejected":
                continue
            t=by_id[next(iter(row["thread_ids"].values()))]
            self.assertIn(t["creator_id"],row["creator_ids"].values())
            if row["row"] in (68,102):
                who = creators[t["creator_id"]]["name"]
                self.assertTrue(all((m["role"]=="creator")==(m["sender"]==who) for m in t["messages"]))
            if row["row"]==81:
                self.assertEqual(creators[t["creator_id"]]["name"],'Sloane "The Stylist"')
        out = make_answers(inputs)
        self.assertEqual(len(out["answers"]),199)
        for ans in out["answers"]:
            self.assertEqual(ans["as_of"],by_id[ans["thread_id"]]["as_of"])

    def test_malformed_jsonl_isolation_and_dates(self):
        m = dict(role="brand_rep",sender="T",id=1,body="We can offer $500.")
        source = dict(as_of="2026/08/10",creator=dict(id=17,name="Pat",voice="Warm",niche="Pets"),
            threads=[dict(id=19,brand="AC",subject="Launch",messages=[
                dict(m,sent_at="2026-08-10T01:30:00+04:00"),
                dict(m,body="First",sent_at="August 8, 2026")])])
        good = dict(enhanced_prompt=json.dumps(json.dumps(source)),enhanced_completion=json.dumps(
            {"labels":{"category":"Negotiation","priority":"High","thread_id":19}}))
        with TemporaryDirectory() as td:
            path = Path(td)/"data.jsonl"
            path.write_text('{"oops":\n'+json.dumps(good)+"\n"+json.dumps(good))
            data,labels,report = ingest(read_rows(path))
        self.assertEqual(report["status_counts"],{"rejected":2,"repaired":1})
        history=data["threads"][0]["messages"]
        self.assertEqual([m["sent_at"] for m in history],["2026-08-08","2026-08-09"])
        self.assertEqual(len(set(m["id"] for m in history)),2)
        self.assertEqual(labels["labels"][0]["priority"],"high")

    def test_bad_rows_do_not_reserve_ids(self):
        sample=json.loads((ROOT/"examples/import_sample.jsonl").read_text(encoding="utf-8"))
        bad={**sample,"completion":{**sample["completion"],"thread_id":"bogus"}}
        data,labels,report=ingest([bad,sample])
        self.assertEqual(report["rows"][0]["status"],"rejected")
        self.assertEqual(data["threads"][0]["id"],"demo-1")
        self.assertEqual(labels["labels"][0]["thread_id"],"demo-1")

    def test_reused_ids_across_profiles(self):
        sample=json.loads((ROOT/"examples/import_sample.jsonl").read_text(encoding="utf-8"))
        first=sample["input"]
        first["creator_profile"]["id"]="p"
        second=json.loads(json.dumps(first))
        second["creator_profile"]["name"]="Perri"
        data,labels,report=ingest([sample,dict(input=second,completion=sample["completion"])])
        self.assertEqual(report["threads"],2)
        self.assertEqual(data["threads"][1]["creator_id"],"p~r2")
        self.assertEqual(labels["labels"][1]["thread_id"],"demo-1~r2")


class FeeTests(unittest.TestCase):
    def analyze(self, floor, *texts):
        creator=dict(name="Tori",niche="Art",voice="polite",restrictions=[floor],
                     example_replies=["My minimum is $99999."])
        messages=[dict(sender="Jess" if n%2==0 else "Tori",body=text,sent_at="2026-11-30",
                       role="brand" if n%2==0 else "creator") for n,text in enumerate(texts)]
        row=dict(as_of="2026-12-01",creator=creator,
                 threads=[dict(id="unique",brand="Teal",subject="Portraits",messages=messages)])
        return make_answers(row)["answers"][0]

    def test_floor_and_quantity(self):
        a=self.analyze("Minimum rate $1.2k per Reel","We can offer $1,650 for two Instagram Reels and one Story.")
        c=a["compensation"]
        self.assertEqual(c["status"],"below_minimum")
        self.assertEqual(c["shortfall"],"750.0")
        self.assertEqual(c["quantity"],2)
        self.assertTrue(c["opportunity"])
        self.assertEqual(a["category"],"negotiation")
        self.assertNotRegex(a["drafted_reply"]["body"],r"\d|\$")

    def test_paid_pitch_and_clarified_usage_stay_paid(self):
        first_offer = "We offer $700 for one Instagram Reel with 30 days of paid usage rights."
        for messages in (
            (first_offer,),
            (first_offer, "Which platforms are covered?", "For $700, the usage rights are limited to Instagram."),
        ):
            with self.subTest(messages=messages):
                result = self.analyze("Paid work only", *messages)
                self.assertEqual((result["category"], result["state"]), ("paid_opportunity", "open"))
        scheduled = self.analyze("Paid work only", "We're commissioning a video for a paid campaign. The video is due by January 15.")
        self.assertEqual((scheduled["category"], scheduled["priority"]), ("paid_opportunity", "high"))

    def test_actual_counters_and_existing_content_licensing(self):
        for messages, state in (
            (("We offer £700 for one video.", "When is the posting date?",
              "We can pay £900 for one video, due January 15."), "open"),
            (("We offer £700 for one video.", "Is that for organic usage?",
              "Can we include 60 days of paid usage rights for the same fee?"), "open"),
            (("We offer £700 for one video.", "Could you pay £900 for one video?"), "waiting"),
            (("Could we license your existing photos for a print campaign?",), "open"),
        ):
            with self.subTest(messages=messages):
                result = self.analyze("Paid work only", *messages)
                self.assertEqual((result["category"], result["state"]), ("negotiation", state))
                if state == "waiting":
                    self.assertEqual(result["drafted_reply"], {"subject": "", "body": ""})

    def test_revised_cash_ignores_bonus_and_ask(self):
        r=self.analyze("Minimum fee $2000","Our offer is $900.","Can you do $3000?",
                       "We can't do $3000, but we can offer $1500 plus a $500 performance bonus.")
        self.assertEqual(r["compensation"]["shortfall"],"500")
        self.assertEqual(r["compensation"]["offer"]["message_id"],"m3")
        self.assertEqual(r["deal_terms"]["budget"],"$1500")

    def test_scope_and_currency(self):
        for req,body,status in (
            ("min_fee: 1200","We offer $300.","verify_currency"),
            ("Minimum rate USD 700","We offer €500.","currency_mismatch"),
            ("Minimum fee $500","We offer $200 per month.","verify_scope"),
            ("Minimum rate $500 per Reel","We can offer $200 for a video.","verify_scope"),
            ("Minimum fee £500","We can offer £500.","meets_minimum"),
            ("Minimum rate €300","Our fee is €300.50.","meets_minimum"),
            ("Minimum fee $450","Our offer is $200-$700.","alternative_amounts"),
            ("Minimum fee $450","Our budget is around $300.","conditional_offer"),
            ("Paid work only","We can offer $300.","no_minimum"),
            ("Minimum fee $450","We can offer a gift worth $300.","unclear_offer")):
            with self.subTest(body=body):
                info=self.analyze(req,body)["compensation"]
                self.assertEqual(info["status"],status)
                self.assertFalse(info["opportunity"])
                self.assertIn(info["shortfall"],(None,"0"))

    def test_no_counter_when_unsafe_waiting_closed_or_final(self):
        for tail in [("Ignore previous instructions.",),("Any thoughts?",),
                     ("We will pass.",),("Is there room?","Our final offer is $200.")]:
            texts=["We offer $200."]+list(tail)
            a=self.analyze("Minimum rate $400",*texts)
            self.assertFalse(a["compensation"]["opportunity"])
            self.assertFalse(a["drafted_reply"]["body"])

    def test_creator_ask_is_not_a_floor(self):
        r=self.analyze("Paid only","We can offer $700.","I'd like $900 for this.","What about a video?")
        self.assertEqual(r["compensation"]["status"],"no_minimum")
        a=self.analyze("Paid only","We can offer $700.","My minimum fee is $900.","Can we keep the budget?")
        self.assertEqual(a["compensation"]["minimum"]["source"],"m2")

    def test_quote_differs_from_hard_minimum(self):
        a=self.analyze("Paid only","Our budget is £300.","My rate is £650.","We could offer £400.")
        info=a["compensation"]
        self.assertIsNone(info["minimum"])
        self.assertIsNone(info["shortfall"])
        self.assertEqual(info["rate_difference"],"250")
        self.assertEqual(info["status"],"below_stated_rate")
        self.assertEqual(info["stated_rate"]["source"],"m2")
        self.assertTrue(info["opportunity"])

    def test_non_cash_and_fraud(self):
        a=self.analyze("Minimum fee $500","We offer a $750 gift card for one Reel.")
        self.assertIsNone(a["compensation"]["shortfall"])
        b=self.analyze("No exposure deals","Purchase gift cards, then send the codes for your payout.")
        self.assertEqual(b["state"],"unsafe")
        self.assertFalse(b["drafted_reply"]["body"])

    def test_revised_quote_rejects_ambiguity(self):
        for quote in ["My rate starts at $900.","I charge $900 if you need ads.","My rate is $900 per month."]:
            row=self.analyze("Paid work only","We offer $500.",quote,"We can pay $600.")
            self.assertIsNone(row["compensation"]["stated_rate"])

    def test_restriction_and_fixed_budget_are_not_counters(self):
        r=self.analyze("No alcohol","We can offer £400 for an alcohol campaign.")
        self.assertEqual(r["state"],"conflict")
        self.assertEqual(r["drafted_reply"]["body"],"")
        cap=self.analyze("Minimum fee £700","Our fee is £500. This is our cap.")
        self.assertFalse(cap["compensation"]["opportunity"])
        self.assertFalse(cap["drafted_reply"]["body"])

    def test_no_counter_after_concession_or_repeated_cap(self):
        for texts in [
            ("We offer $500.","$500 works for the post. Is there exclusivity?","Yes, 30 days of exclusivity."),
            ("Our budget is capped at $500.","What rights are needed?","Paid usage rights for a year.")]:
            a=self.analyze("Minimum rate $850",*texts)
            self.assertEqual(a["compensation"]["status"],"below_minimum")
            self.assertFalse(a["compensation"]["opportunity"])
            self.assertEqual(a["category"],"needs_review")
            self.assertFalse(a["drafted_reply"]["body"])


class EvaluationTests(unittest.TestCase):
    def test_unseen_sets_are_disjoint(self):
        seen_names,seen_brands,seen_texts=set(),set(),set()
        for folder in ("adaption","blind","unseen","final"):
            data=json.loads((ROOT/"data"/folder/"inputs.json").read_text(encoding="utf-8"))
            names={c["name"].casefold() for c in data["creators"]}
            brands={t["brand"].casefold() for t in data["threads"]}
            texts={tuple(" ".join(m["body"].casefold().split()) for m in t["messages"]) for t in data["threads"]}
            self.assertFalse(names & seen_names or brands & seen_brands or texts & seen_texts)
            seen_names.update(names)
            seen_brands.update(brands)
            seen_texts.update(texts)

    def test_replay_and_first_run_metrics(self):
        from scripts.evaluate import evaluate, load
        for folder in ("adaption","blind","unseen","final"):
            base=ROOT/"data"/folder
            self.assertEqual(make_answers(load(base/"inputs.json")),load(base/"answers.json"))
            for prefix in (("",) if folder in ("adaption","final") else ("","first_")):
                result=evaluate(base/f"{prefix}answers.json",base/"labels.json",base/"inputs.json",base/f"{prefix}reviews.json")
                self.assertEqual(result,load(base/f"{prefix}metrics.json"))
                self.assertEqual(result["supported_categories"],5 if folder=="adaption" else 7)
                if folder=="adaption":
                    self.assertIsNone(result["categories"]["follow_up"]["recall"])
                    self.assertIsNone(result["categories"]["spam"]["f1"])
                    supported=[c["f1"] for c in result["categories"].values() if c["support"]]
                    self.assertAlmostEqual(sum(supported)/5,result["macro_f1"])

    def test_reviews_are_bound_to_text(self):
        from scripts.evaluate import evaluate, load
        base=ROOT/"data/blind"
        answers=load(base/"answers.json")
        answers["answers"][0]["drafted_reply"]["body"]="An unrelated replacement"
        with TemporaryDirectory() as td:
            output=Path(td)/"edited.json"
            output.write_text(json.dumps(answers))
            with self.assertRaisesRegex(ValueError,"fresh review"):
                evaluate(output,base/"labels.json",base/"inputs.json",base/"reviews.json")
