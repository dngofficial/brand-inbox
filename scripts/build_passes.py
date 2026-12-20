"""Rebuild both export passes, check for overlapping examples and prepare a joint inbox."""
from collections import Counter
from itertools import combinations
import hashlib
import json
import re
from app.importer import ingest, read_rows, unique
from app.llm import atomic_write
from app.loader import normalize
from app.service import ROOT

DATA = ROOT/"data"


def save(path, value):
    atomic_write(path,json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def normalized(value):
    return " ".join(re.findall(r"\w+",value.casefold()))


def conversation(t):
    return tuple((m["role"],normalized(m["body"])) for m in t["messages"])


def overlap(first,second):
    names = lambda data: {normalized(c["name"]) for c in data["creators"]}
    common = names(first) & names(second)
    exact,similar = [],[]
    threads=first["threads"]+second["threads"]
    keys=[conversation(t) for t in threads]
    def grams(key):
        words=" ".join(body for _,body in key).split()
        return set(zip(words,words[1:],words[2:]))
    shingles=[grams(k) for k in keys]
    for i,j in combinations(range(len(keys)),2):
        ids=[threads[i]["id"],threads[j]["id"]]
        if keys[i]==keys[j]:
            exact.append(ids)
            continue
        a,b=shingles[i],shingles[j]
        if min(len(a),len(b))<8:
            continue
        both=len(a & b)
        score=both/(len(a)+len(b)-both)
        if score>=0.65:
            similar.append(dict(threads=ids,jaccard=round(score,4)))
    return dict(shared_creator_names=sorted(common),exact_conversations=exact,
                possible_duplicates=similar,method="Normalized roles and text for exact duplicates. Word trigram Jaccard >= 0.65 for pairs with at least 8 trigrams.")


def remap(records, used, batch):
    """Retain each separate export's IDs unless an earlier batch used them."""
    lookup = {}
    for record in records:
        original = record["id"]
        if original in lookup:
            raise ValueError("Duplicate ID within one normalized export")
        lookup[original] = unique(original, used, batch)
        used.add(lookup[original])
    return lookup


def merge(passes):
    if len(passes) not in (2, 4):
        raise ValueError("Expected two or four normalized exports")
    data = dict(as_of=None, creators=[], threads=[])
    title = "Adaption passes 1 and 2" if len(passes)==2 else "Adaption passes 1–3"
    labels = dict(provenance=title + ", synthetic, unreviewed", labels=[])
    source, changes, parts = {}, [], []
    creator_ids, thread_ids = set(), set()
    for n, (part, refs, audit) in enumerate(passes, 1):
        normalize(part)
        cids = remap(part["creators"], creator_ids, n)
        tids = remap(part["threads"], thread_ids, n)
        for kind, lookup in (("creator", cids), ("thread", tids)):
            for old, new in lookup.items():
                if old != new:
                    changes.append(dict(batch=n, kind=kind, original=old, combined=new))
        creators = [dict(c, id=cids[c["id"]]) for c in part["creators"]]
        threads = [dict(t, id=tids[t["id"]], creator_id=cids[t["creator_id"]])
                   for t in part["threads"]]
        parts.append(dict(creators=creators, threads=threads))
        data["creators"].extend(creators)
        data["threads"].extend(threads)
        for ref in refs["labels"]:
            output = dict(ref, thread_id=tids[ref["thread_id"]])
            if "creator_id" in ref:
                output["creator_id"] = cids[ref["creator_id"]]
            labels["labels"].append(output)
        for row in audit["rows"]:
            if row["status"] != "rejected":
                for tid in row["thread_ids"].values():
                    if tids[tid] in source:
                        raise ValueError("Duplicate provenance for one thread")
                    meta = dict(batch=min(n,3), row=row["row"])
                    if n >= 3:
                        item = next(s for s in row["scenarios"] if s.get("thread_id")==tid)
                        meta.update(export=("A" if n==3 else "B"), position=item["thread_positions"][0])
                    source[tids[tid]] = meta
    rest = {k:[r for part in parts[1:] for r in part[k]] for k in ("creators","threads")}
    report = overlap(parts[0],rest)
    if len(parts)>2:
        report["shared_creator_names_by_pair"] = {
            f"{i+1}/{j+1}":sorted({normalized(c["name"]) for c in parts[i]["creators"]} &
                                   {normalized(c["name"]) for c in parts[j]["creators"]})
            for i,j in combinations(range(len(parts)),2)}
    if report["exact_conversations"]:
        raise ValueError("Resolve duplicate conversations before merging")
    normalize(data)
    expected = Counter(t["id"] for t in data["threads"])
    if expected != Counter(r["thread_id"] for r in labels["labels"]) or set(source) != set(expected):
        raise ValueError("Incomplete or ambiguous combined labels or provenance")
    report.update(threads=len(expected), categories=dict(Counter(r["category"] for r in labels["labels"])),
                  sources=source, remapped_ids=changes)
    # This map contains only file and row numbers. It is stripped before inference.
    data["sources"] = source
    return data, labels, report


def build():
    passes=[]
    for n,folder in enumerate(("adaption","pass2"),1):
        source=DATA/folder/"source.json"
        current=ingest(read_rows(source),provenance=f"Adaption creator_email_management pass {n}, synthetic, unreviewed")
        current[2]["sha256"]=hashlib.sha256(source.read_bytes()).hexdigest()
        passes.append(current)
    combined=merge(passes)
    from scripts.pass3 import integrate
    integrate(passes)
    for folder,content in zip(("adaption","pass2","combined"),[*passes,combined]):
        for filename,value in zip(("inputs","labels","audit"),content):
            save(DATA/folder/f"{filename}.json",value)
        print(folder,len(content[0]["threads"]),content[2]["categories"])


if __name__=="__main__":
    build()
