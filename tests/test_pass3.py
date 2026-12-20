import hashlib
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from app.cli import make_answers
from app.importer import read_rows
from app.llm import ChatProvider
from app.scenarios import flatten
from scripts.build_passes import DATA
from scripts.evaluate import evaluate, load
from scripts.pass3 import check_split

P3 = DATA / "pass3"


def example():
    return dict(input=dict(as_of="2026-12-19",
        creators=[dict(id=1, name="Jo", niche="Wood", voice=["Brief","Warm"]),
                  dict(id=2, name="Rae", niche="Glass", voice="Formal")],
        threads=[dict(id=str(i), creator_id=i, subject="Materials", brand="Ink",
            messages=[dict(sender="Rep",role="brand",sent_at="2026-10-01",body="We offer $800."),
                      dict(sender=name,role="creator",sent_at="2026-12-10",
                           body="Can you send the brief for " + name + "?")])
                 for i,name in enumerate(["Jo","Rae"],1)]),
        completion=dict(labels=[dict(category="follow_up",priority="normal",thread_id=i,
                                     creator_id=i,reference_reply=f"SECRET {i}") for i in [2,1]]))


class JoinTests(unittest.TestCase):
    def test_shuffle_and_opaque_identifiers(self):
        row=example()
        row["input"]["threads"][0]["category"]="SECRET"
        row["input"]["threads"][0]["messages"][1]["priority"]="SECRET"
        row["input"]["creators"].reverse()
        inputs, refs, audit = flatten([row], "stalled")
        self.assertEqual(len(inputs["threads"]),2)
        self.assertNotIn("SECRET",json.dumps(inputs))
        for t,l in zip(inputs["threads"],refs["labels"]):
            self.assertEqual(t["id"],l["thread_id"])
            self.assertEqual(t["creator_id"],l["creator_id"])
            self.assertEqual(l["reference_reply"],"SECRET 1" if t["messages"][-1]["sender"]=="Jo" else "SECRET 2")
        self.assertEqual(audit["rows"][0]["scenarios"][0]["label_positions"],[2])

    def test_ambiguous_join_quarantines_only_affected_sibling(self):
        for kind in ["thread","creator","claim","missing","unknown","duplicate","unlabeled"]:
            with self.subTest(kind=kind):
                row=example()
                ts=row["input"]["threads"]
                refs=row["completion"]["labels"]
                if kind=="thread": ts.append(deepcopy(ts[0]))
                if kind=="creator": row["input"]["creators"].append(deepcopy(row["input"]["creators"][0]))
                if kind=="claim": refs[1]["creator_id"]=2
                if kind=="missing": del ts[0]["creator_id"]
                if kind=="unknown": ts[0]["creator_id"]="alien"
                if kind=="duplicate": refs.append(deepcopy(refs[1]))
                if kind=="unlabeled": refs.pop()
                data, labels, audit=flatten([row],"stalled")
                self.assertEqual(len(data["threads"]),1)
                self.assertEqual(labels["labels"][0]["reference_reply"],"SECRET 2")
                self.assertEqual(audit["rows"][0]["status"],"partial")

    def test_reused_ids_and_duplicates(self):
        first=example()
        second=deepcopy(first)
        second["input"]["creators"][0]["name"]="Kat"
        last=second["input"]["threads"][0]["messages"][-1]
        last.update(sender="Kat",body="Can you share the delivery date?")
        inputs,labels,report=flatten([first,second],"stalled")
        self.assertEqual(len({t["id"] for t in inputs["threads"]}),3)
        self.assertEqual(len(inputs["creators"]),3)
        self.assertEqual(report["scenarios"],{"accepted":3,"rejected":1})
        self.assertIn("Duplicate conversation",report["rows"][1]["scenarios"][1]["reason"])

    def test_chronology_and_outstanding_question(self):
        for age in (6,7,30,31,-1):
            row=example()
            t=row["input"]["threads"][0]
            t["messages"][-1]["sent_at"]=str(date(2026,12,19)-timedelta(days=age))
            expected=age in (7,30)
            self.assertEqual(flatten([row],"stalled")[2]["threads"],1+expected)
            if age>=0:
                raw=flatten([row],"matched")[0]
                answer=next(a for a in make_answers(raw)["answers"] if a["thread_id"]==raw["threads"][0]["id"])
                self.assertEqual(answer["state"]=="stalled",expected)
                self.assertEqual(bool(answer["drafted_reply"]["body"]),expected)
        for update in [dict(role="brand"),dict(sent_at="2026-09-01"),dict(body="I'll pass."),
                       dict(body="Thanks!"),dict(body="I will circle back after my review.")]:
            row=example()
            row["input"]["threads"][0]["messages"][-1].update(update)
            self.assertEqual(flatten([row],"stalled")[2]["threads"],1)
        row=example()
        row["input"]["threads"][0]["messages"][0]["body"]="Please wait until 2027-01-01."
        self.assertEqual(flatten([row],"stalled")[2]["threads"],1)

    def test_invalid_spam_reply(self):
        data, _, _=flatten([example()],"spam")
        self.assertFalse(data["threads"])
        row=example()
        for ref in row["completion"]["labels"]: ref["category"]="spam"
        self.assertFalse(flatten([row],"spam")[0]["threads"])


class ExportTests(unittest.TestCase):
    def test_raw_replay_and_provenance(self):
        for sub,mode,count in (("spam","spam",40),("followups","stalled",102)):
            base=P3/sub
            source=base/"source.json"
            audit=load(base/"audit.json")
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),audit["sha256"])
            data,refs,report=flatten(read_rows(source),mode,audit["provenance"])
            self.assertEqual(data,load(base/"inputs.json"))
            self.assertEqual(refs,load(base/"labels.json"))
            self.assertEqual(dict(report,sha256=audit["sha256"]),audit)
            self.assertEqual(len(data["threads"]),count)
            self.assertEqual(len({r["thread_id"] for r in refs["labels"]}),count)
            for term in ("reference_reply","reference_deal_terms","Input Data:","Based on this data",
                         "adaption_pass3","p3f-","p3s-",'"category":','"priority":'):
                self.assertNotIn(term,json.dumps(data))
            if sub=="spam":
                self.assertEqual(report["changes"]["linked sole creator to missing thread creator_id"],15)
            else:
                self.assertEqual(audit["scenarios"],dict(accepted=102,rejected=13,unlabeled=273))
                self.assertEqual([r["row"] for r in audit["rows"] if r["status"]=="rejected"],[14,29,32,34,38])
                self.assertEqual(len(audit["rows"][0]["thread_ids"]),28)
                self.assertEqual(len(audit["rows"][23]["thread_ids"]),40)
                self.assertEqual(len(audit["rows"][36]["thread_ids"]),2)
                for t in data["threads"]:
                    last=t["messages"][-1]
                    self.assertEqual(last["role"],"creator")
                    self.assertIn((date.fromisoformat(t["as_of"])-date.fromisoformat(last["sent_at"])).days,range(7,31))

    def test_cli_strict_and_partial(self):
        with TemporaryDirectory() as td:
            out,refs,report=[Path(td)/(k+".json") for k in ("data","refs","audit")]
            args=[sys.executable,"-m","app.importer",str(P3/"followups/source.json"),
                  "--output",str(out),"--labels",str(refs),"--report",str(report),"--scenarios","stalled"]
            self.assertNotEqual(subprocess.run(args+["--strict"],capture_output=True).returncode,0)
            self.assertFalse(out.exists())
            self.assertEqual(load(report)["scenarios"]["rejected"],13)
            subprocess.run(args,check=True,capture_output=True)
            self.assertEqual(load(out),load(P3/"followups/inputs.json"))

    def test_local_blocks_for_both_live_paths(self):
        with patch.dict(os.environ,ADAPTION_API_KEY="test-only",OPENAI_API_KEY="test-only"), \
             patch.object(ChatProvider,"request") as request:
            for provider in ("openai","adaption","fixture"):
                answers=make_answers(load(P3/"spam/inputs.json"),provider)["answers"]
                self.assertEqual(len(answers),40)
                for r in answers:
                    self.assertEqual((r["category"],r["state"],r["provider"]),("spam","unsafe","local-safety"))
                    self.assertEqual(r["drafted_reply"],{"subject":"","body":""})
                    self.assertFalse(r["compensation"]["opportunity"])
            request.assert_not_called()

    def test_split_and_replay(self):
        dev=load(DATA/"development/inputs.json")
        hold=load(DATA/"heldout/inputs.json")
        check_split(dev,hold)
        with self.assertRaises(ValueError): check_split(hold,hold)
        mapping=load(P3/"audit.json")["mapping"]
        def rows(data):
            return {(mapping[t["id"]]["export"],mapping[t["id"]]["row"])
                    for t in data["threads"] if t["id"] in mapping}
        self.assertFalse(rows(dev) & rows(hold))
        self.assertEqual(len(hold["threads"]),30)
        self.assertEqual(len(dev["threads"]),523)
        for folder in ("pass3","inbox","development","heldout"):
            p=DATA/folder
            self.assertEqual(make_answers(load(p/"inputs.json")),load(p/"answers.json"))
            result=evaluate(p/"answers.json",p/"labels.json",p/"inputs.json",
                            p/"reviews.json" if folder=="heldout" else None)
            self.assertEqual(result,load(p/"metrics.json"))
            self.assertEqual(result["spam_safety"]["drafts"],0)
            self.assertEqual(result["matched"],result["expected"])
            if folder=="heldout":
                self.assertEqual(result["stalled"]["positives"],8)
                self.assertEqual(result["stalled"]["tn"],22)
                self.assertEqual(result["categories"]["spam"]["true_positive"],10)
