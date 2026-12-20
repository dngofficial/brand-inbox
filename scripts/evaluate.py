"""Evaluate separate reference data, optionally joining independent draft reviews."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from math import fsum
from pathlib import Path
import re

CATEGORIES = ("paid_opportunity","gifting","negotiation","follow_up","decline","needs_review","spam")
TERMS = ("budget","deliverables","timeline","usage_rights","exclusivity")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def indexed(rows, key):
    mapping = {r[key]:r for r in rows}
    if len(rows)!=len(mapping):
        raise ValueError("Duplicate IDs")
    return mapping


def safe_ratio(count, total):
    return count/total if total else None


def normalize_term(value):
    if value is None:
        return None
    text = " ".join(str(value).casefold().split())
    if re.fullmatch(r"(?:none|n/a|unknown|not (?:specified|mentioned|discussed|applicable|provided)(?: in (?:thread|correspondence))?)[.]?",text):
        return None
    return text


def scalar_fee(value):
    if value is None:
        return None
    m = re.fullmatch(r"(usd|eur|gbp|cad|aud|inr|[$€£₹])?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?(k)?\s*(usd|eur|gbp|cad|aud|inr)?",value)
    if not m:
        return None
    prefix,whole,frac,k,suffix=m.groups()
    number=Decimal(whole.replace(",","")+"."+(frac or "0"))*(1000 if k else 1)
    unit = suffix or prefix
    return number,{"€":"eur","£":"gbp","₹":"inr"}.get(unit,unit)


def term_scores(labels,actual):
    metrics={}
    scalar = scalar_right = 0
    for k in TERMS:
        n=known=equal=raw_equal=extra=returned=0
        for tid,l in labels.items():
            if k not in l.get("reference_deal_terms",{}):
                continue
            n+=1
            expected=l["reference_deal_terms"][k]
            value=actual.get(tid,{}).get("deal_terms",{}).get(k)
            a,b=normalize_term(expected),normalize_term(value)
            if a is not None:
                known+=1
                raw_equal+=int(expected==value)
                equal+=int(a==b)
                if k=="budget" and scalar_fee(a):
                    scalar+=1
                    ref=scalar_fee(a)
                    pred=scalar_fee(b)
                    if pred and ref[0]==pred[0] and (not ref[1] or ref[1]==pred[1]):
                        scalar_right+=1
            elif b is not None:
                extra+=1
            returned+=int(b is not None)
        if n:
            metrics[k]=dict(annotated=n,known=known,matched=equal,literal_matches=raw_equal,
                predicted=returned,extra_on_unknown=extra,accuracy=safe_ratio(equal,known),
                precision=safe_ratio(equal,returned))
    total=sum(c["known"] for c in metrics.values())
    matched=sum(c["matched"] for c in metrics.values())
    return dict(by_field=metrics,known=total,matched=matched,accuracy=safe_ratio(matched,total),
                scalar_fee=dict(known=scalar,matched=scalar_right,accuracy=safe_ratio(scalar_right,scalar)))


def review_stats(review_file,actual,threads):
    obj=load(review_file)
    reviews=indexed(obj["reviews"],"thread_id")
    scores=Counter()
    for tid,review in reviews.items():
        if tid not in actual or tid not in threads:
            raise ValueError("Unknown review ID")
        body=actual[tid]["drafted_reply"]["body"]
        if review["sha256"]!=hashlib.sha256(body.encode()).hexdigest():
            raise ValueError("Draft changed. Obtain a fresh review.")
        if review["rating"] not in ("usable","edit","reject","correct_abstention","missed_reply"):
            raise ValueError("Unrecognized rating")
        if bool(body)!=(review["rating"] in ("usable","edit","reject")) or not review["reason"].strip():
            raise ValueError("Review inconsistent with draft")
        scores[review["rating"]]+=1
    drafted=sum(scores[k] for k in ("usable","edit","reject"))
    return dict(reviewer=obj["reviewer"],sample=obj["sample"],reviewed=len(reviews),
                drafted=drafted,ratings=dict(scores),usable_as_written=safe_ratio(scores["usable"],drafted))


def evaluate(answer_file, label_file, input_file=None, review_file=None):
    output=load(answer_file)
    actual=indexed(output["answers"],"thread_id")
    labels=indexed(load(label_file)["labels"],"thread_id")
    if not labels:
        raise ValueError("Empty labels")
    if any(r.get("category") not in CATEGORIES or r.get("priority") not in ("low","normal","high")
           for r in [*labels.values(),*actual.values()]):
        raise ValueError("Invalid category or priority")
    matched=actual.keys() & labels.keys()
    def accuracy(key):
        return sum(actual[i][key]==labels[i][key] for i in matched)/len(labels)
    per_category={}
    for cat in CATEGORIES:
        tp=sum(labels[i]["category"]==actual[i]["category"]==cat for i in matched)
        expected=sum(l["category"]==cat for l in labels.values())
        predicted=sum(a["category"]==cat for a in actual.values())
        per_category[cat]=dict(support=expected,predicted=predicted,true_positive=tp,
            precision=safe_ratio(tp,predicted),recall=safe_ratio(tp,expected),
            f1=2*tp/(expected+predicted) if expected else None)
    supported=[v["f1"] for v in per_category.values() if v["support"]]
    result=dict(expected=len(labels),matched=len(matched),missing_ids=sorted(labels.keys()-actual.keys()),
        unexpected_ids=sorted(actual.keys()-labels.keys()),category_accuracy=accuracy("category"),
        priority_accuracy=accuracy("priority"),macro_f1=fsum(supported)/len(supported),
        supported_categories=len(supported),categories=per_category,
        majority_accuracy=max(v["support"] for v in per_category.values())/len(labels),
        providers=dict(Counter(r["provider"] for r in actual.values())),
        generated_drafts=sum(bool(r["drafted_reply"]["body"]) for r in actual.values()))
    checks=[i for i in labels if "abstain" in labels[i]]
    if checks:
        withheld={i for i in checks if i in matched and not actual[i]["drafted_reply"]["body"]}
        required={i for i in checks if labels[i]["abstain"]}
        result["abstention"]=dict(required=len(required),withheld=len(withheld),
            correctly_withheld=len(withheld & required),missed_ids=sorted(required-withheld),
            agreement=sum((i in withheld)==(i in required) for i in checks if i in matched)/len(checks))
    # Follow-up is a broader category than a stalled, creator-last request.
    annotated = {i for i,l in labels.items() if type(l.get("stalled")) is bool}
    if annotated:
        positives = {i for i in annotated if labels[i]["stalled"]}
        detected = {i for i in annotated & set(actual) if actual[i].get("state") == "stalled"}
        good = len(positives & detected)
        result["stalled"] = dict(annotated=len(annotated), positives=len(positives), predicted=len(detected),
            tp=good, fp=len(detected-positives), fn=len(positives-detected),
            tn=len((annotated & set(actual)) - positives - detected),
            precision=safe_ratio(good,len(detected)), recall=safe_ratio(good,len(positives)),
            f1=safe_ratio(2*good,len(positives)+len(detected)))
        spam = {i for i in labels if labels[i]["category"]=="spam"}
        result["spam_safety"] = dict(support=len(spam),missing=len(spam-set(actual)),
            drafts=sum(bool(actual[i]["drafted_reply"]["body"]) for i in spam & set(actual)),
            local_blocks=sum(actual[i].get("provider")=="local-safety" for i in spam & set(actual)))
        for i in matched:
            if "creator_id" in labels[i] and labels[i]["creator_id"] != actual[i].get("creator_id"):
                raise ValueError("Reference creator mismatch")
    result["commercial_terms"]=term_scores(labels,actual)
    result["compensation_status"]=dict(Counter(r.get("compensation",{}).get("status","unavailable") for r in actual.values()))
    result["negotiation_opportunities"]=sum(bool(r.get("compensation",{}).get("opportunity")) for r in actual.values())
    expected={i:l["expected_fee_status"] for i,l in labels.items() if l.get("expected_fee_status")}
    if expected:
        correct=sum(actual.get(i,{}).get("compensation",{}).get("status")==status for i,status in expected.items())
        result["fee_status"]=dict(known=len(expected),matched=correct,accuracy=correct/len(expected))
    if input_file:
        data=load(input_file)
        threads=indexed(data["threads"],"id")
        total=supported=0
        for tid,a in actual.items():
            t=threads.get(tid,{})
            if t and (a.get("creator_id")!=t.get("creator_id",data.get("creator",{}).get("id","default"))
                      or a.get("as_of",output.get("as_of"))!=t.get("as_of",data.get("as_of"))):
                raise ValueError("Wrong creator or evaluation date")
            messages={m.get("id",f"m{n}"):m for n,m in enumerate(t.get("messages",[]),1)}
            for key,value in a["deal_terms"].items():
                if value is None:
                    continue
                total+=1
                m=messages.get(a.get("term_sources",{}).get(key))
                if m and m["role"]=="brand" and value and value in m["body"]:
                    supported+=1
        result["literal_grounding"]={"quoted":total,"verified":supported}
    if review_file:
        if not input_file:
            raise ValueError("Reviews require inputs")
        result["draft_usefulness"]=review_stats(review_file,actual,threads)
    result["note"]="Macro F1 averages supported reference classes. Term accuracy uses case/space normalized matches on known values. Quotes verify source text only."
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--answers",default="answers.json")
    p.add_argument("--labels",required=True)
    p.add_argument("--input")
    p.add_argument("--reviews")
    a=p.parse_args()
    print(json.dumps(evaluate(a.answers,a.labels,a.input,a.reviews),indent=2))
