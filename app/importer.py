"""Audit an external export row by row. Keep references separate from runtime input."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import sys

from .contracts import CATEGORIES, PRIORITIES, TERMS
from .llm import atomic_write
from .loader import normalize, objects, require_string, strict_json


def pick(row, *keys, default=None):
    return next((row[k] for k in keys if row.get(k) not in (None, "")), default)


def decode(value, changes, field):
    for depth in range(3):
        if not isinstance(value, str):
            return value
        text = value.strip().lstrip("\ufeff")
        # Some exports wrap one complete object in task prose or comparison notes.
        # Only remove a recognized boundary. Never execute or forward the preamble.
        if field in ("input","completion") and "{" in text and not text.startswith(("{","[",'"')):
            prefix, _, rest = text.partition("{")
            marker = (r"^Input Data:\s*$" if field=="input"
                      else r"^(?:\*\*|# )?Step 2 [—-] Fuse(?:\*\*)?\s*$")
            if re.fullmatch(marker,prefix.strip().splitlines()[-1],re.I) and "}" not in prefix:
                text = "{"+rest
                changes.append(f"{field}: discarded export preamble")
        if text.startswith("```") and text.endswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text[:-3], flags=re.I)
            changes.append(f"{field}: removed code fence")
        if depth:
            changes.append(f"{field}: decoded nested JSON")
        try:
            value = strict_json(text)
        except json.JSONDecodeError as exc:
            # Only a standalone name line with a quoted nickname is safe to repair.
            pattern = r'(?m)^([ \t]*"name"\s*:\s*")([^"\n{}:,]+)"([\w .-]+)"([^"\n{}:,]*)("[ \t]*,?[ \t]*)$'
            fixed, n = re.subn(pattern, lambda m: m[1]+m[2]+r'\"'+m[3]+r'\"'+m[4]+m[5], text)
            if n != 1 or field != "input":
                reason = "not a JSON record" if text[:1] not in ('{','[') else f"invalid JSON at {exc.lineno}:{exc.colno}"
                raise ValueError(f"{field}: {reason}") from exc
            value = strict_json(fixed)
            changes.append("input: escaped inner nickname quotes on name line")
    return value


def read_rows(path):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".csv":
        csv.field_size_limit(2_000_000)
        data = list(csv.DictReader(io.StringIO(text)))
    elif path.suffix.lower() in (".jsonl", ".ndjson"):
        data = [line for line in text.splitlines() if line.strip()]
    else:
        data = strict_json(text)
        if isinstance(data, str):
            data = decode(data, [], "export")
        if isinstance(data, dict):
            data = decode(pick(data, "rows", "data", default=[data]), [], "export")
    if not isinstance(data, list) or not data:
        raise ValueError("Expected one or more export rows")
    return data


def unpack(row, changes):
    source = pick(row, "enhanced_prompt", "input", "prompt", "inputs", default=row)
    target = pick(row, "enhanced_completion", "completion", "output", "target", "label", "labels")
    if source is row and isinstance(row.get("messages"), list) and not any(
            key in row for key in ("creator","creators","profile","creator_profile")):
        chat = objects(row["messages"], "messages")
        users = [m["content"] for m in chat if m.get("role") == "user"]
        if users:
            if len(users) != 1:
                raise ValueError("Expected one chat user containing the complete input")
            source = users[0]
            target = next((m["content"] for m in chat if m.get("role") == "assistant"), target)
    source = decode(source, changes, "input")
    if not isinstance(source, dict):
        raise ValueError("Expected structured input object")
    if target is None and "category" in source:
        target = {k: v for k, v in source.items() if k in (
            "category", "priority", "reference_reply", "reference_deal_terms", "reference_action")}
    if "enhanced_prompt" in row and not target:
        raise ValueError("Missing enhanced completion")
    completion = decode(target, changes, "completion")
    if target is not None and completion is None:
        raise ValueError("Null completion")
    return source, completion


def identifier(value, changes, field):
    if type(value) is int:
        changes.append(f"{field}: number to string")
        value = str(value)
    return require_string(value, field, 128)


def profile(c, changes):
    result = {"name": pick(c,"name","creator_name"), "niche": pick(c,"niche","industry"),
              "voice": pick(c,"voice","tone","style")}
    if result["niche"] is None:
        result["niche"] = "Unspecified"
        changes.append("missing niche marked unspecified")
    if result["voice"] is None:
        result["voice"] = "Unspecified"
        changes.append("missing voice marked unspecified")
    for key, alias in (("preferences","brand_preferences"), ("restrictions","constraints"),
                       ("example_replies","past_replies")):
        items = pick(c, key, alias, default=[])
        if isinstance(items, str) and items.lstrip().startswith(("[","{")):
            items = decode(items, changes, key)
            changes.append(f"{key}: decoded JSON")
        if isinstance(items, dict):
            changes.append(f"{key}: object to named values")
            if key=="preferences" and items.get("currency") and type(items.get("min_fee")) in (float,int):
                items = {**items, "min_fee":f"{items['currency']} {items['min_fee']}"}
            items = [f"{k}: {v if isinstance(v,str) else json.dumps(v, ensure_ascii=False)}"
                     for k,v in items.items() if v is not None and k not in
                     ("category","priority","reference_reply","reference_action","reference_deal_terms","labels","completion")]
        elif isinstance(items, str):
            changes.append(f"{key}: string to list")
            items = [items]
        result[key] = items
    if "min_fee" in c or "minimum_fee" in c:
        fee = pick(c, "min_fee", "minimum_fee")
        if fee is not None:
            result["preferences"] = result["preferences"] + [f"min_fee: {c.get('currency','')} {fee}".strip()]
            changes.append("profile minimum moved to preferences")
    cid = pick(c,"id","creator_id")
    if cid is None:
        cid = "creator-" + hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()[:16]
        changes.append("generated profile ID")
    result["id"] = identifier(cid, changes, "creator.id")
    return result


def timestamp(value):
    text = require_string(value, "date").strip()
    try:
        stamp = datetime.fromisoformat(text.replace("Z","+00:00"))
    except ValueError:
        for fmt in ("%Y/%m/%d","%d %b %Y","%B %d, %Y","%b %d, %Y"):
            try:
                stamp = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError("Invalid or ambiguous date. Supply ISO dates.")
    return stamp.astimezone(timezone.utc).replace(tzinfo=None) if stamp.tzinfo else stamp


ROLE_MAP = {"brand":"brand", "creator":"creator", "brand_rep":"brand", "external":"brand",
            "inbound":"brand", "outbound":"creator", "influencer":"creator"}


def messages(raw, creator, brand, when, exact, changes):
    items = []
    roles = set()
    creator_roles = set()
    brand_roles = set()
    for m in objects(raw, "messages"):
        role = require_string(pick(m,"role","sender_role","from_role","direction"),"role").strip().casefold()
        sender = pick(m,"sender","from","sender_name")
        if sender is None and role in ROLE_MAP:
            sender = creator["name"] if ROLE_MAP[role]=="creator" else "Brand"
            changes.append("used role or profile for missing sender")
        sender = require_string(sender, "sender")
        name = sender.split("<")[0].strip().casefold()
        roles.add(role)
        if role in ("user", "assistant"):
            if name in (creator["name"].casefold(),creator["id"].casefold(),"creator"):
                creator_roles.add(role)
            if name in (brand.casefold(),"brand","brand_rep") or name.startswith("brand_rep_"):
                brand_roles.add(role)
        elif role not in ROLE_MAP:
            raise ValueError("Unrecognized sender role")
        items.append((m,role,sender))
    mapping = dict(ROLE_MAP)
    if roles & {"user","assistant"}:
        votes = creator_roles | ({"assistant" if r=="user" else "user" for r in brand_roles})
        if len(votes)>1:
            raise ValueError("Conflicting sender identities for chat roles")
        if votes:
            owner = votes.pop()
            changes.append(f"creator role {owner} from sender identity")
        elif "external" in roles and "assistant" not in roles:
            owner = "user"
            changes.append("user opposite external sender")
        elif roles == {"user","assistant"} or (roles == {"user"} and all(
                brand.casefold().split()[0] in sender.casefold() for _,_,sender in items)):
            owner = "assistant"
            changes.append("assumed inbound user / creator assistant convention")
        else:
            raise ValueError("Ambiguous chat roles without sender evidence")
        mapping.update({"user":"creator" if owner=="user" else "brand",
                        "assistant":"creator" if owner=="assistant" else "brand"})
    history, used = [], set()
    for n,(m,role,sender) in enumerate(items,1):
        raw_date = pick(m,"sent_at","timestamp","date")
        stamp = timestamp(raw_date)
        if (exact and stamp > when) or stamp.date() > when.date():
            raise ValueError("Message after evaluation time")
        day = stamp.date().isoformat()
        if day != raw_date:
            changes.append("normalized message timestamps")
        if mapping[role] != m.get("role"):
            changes.append(f"role {role} → {mapping[role]}")
        mid = identifier(pick(m,"id","message_id",default=f"m{n}"), changes, "message.id")
        new = unique(mid,used,n)
        used.add(new)
        if new != mid:
            changes.append(f"message ID {mid} → {new}")
        history.append((stamp,dict(id=new,sender=sender,role=mapping[role],sent_at=day,
                                   body=pick(m,"body","text","content"))))
    ordered = sorted(history,key=lambda item:item[0])
    if history != ordered:
        changes.append("reordered messages by UTC timestamp")
    return [m for _,m in ordered]


def unique(key, used, index):
    candidate = key
    count = 0
    while candidate in used:
        count += 1
        suffix = f"~r{index}" + (f"-{count}" if count>1 else "")
        candidate = key[:128-len(suffix)] + suffix
    return candidate


def read_references(target, mapping, changes):
    if target is None:
        return []
    shared = {}
    if isinstance(target, dict) and "labels" in target:
        shared = {k:target[k] for k in ("reference_deal_terms","reference_reply","reference_action","thread_id")
                  if k in target}
        if shared and len(mapping)!=1:
            raise ValueError("Cannot apply top-level reference to multiple threads")
        target = decode(target.get("labels",target),changes,"labels")
    if isinstance(target, dict):
        changes.append("single label object to list")
        target = [target]
    results, seen = [], set()
    for label in objects(target,"labels"):
        if shared:
            if any(k in label and label[k]!=v for k,v in shared.items()):
                raise ValueError("Conflicting top-level and nested reference")
            label = {**shared,**label}
            changes.append("joined top-level reference to single label")
        if "thread_id" not in label and len(mapping)==1:
            changes.append("linked label to only thread in row")
        default = next(iter(mapping)) if len(mapping)==1 else None
        tid = identifier(label.get("thread_id",default),changes,"label.thread_id")
        if tid not in mapping or tid in seen:
            raise ValueError("Duplicate or mismatched reference ID")
        seen.add(tid)
        ref = {**label, "thread_id":mapping[tid]}
        for key, choices in (("priority",PRIORITIES),("category",CATEGORIES)):
            value = require_string(ref.get(key),key).strip().casefold().replace("-","_").replace(" ","_")
            if value not in choices:
                raise ValueError(f"Unknown reference {key}")
            if value != ref[key]:
                changes.append(f"normalized {key}")
            ref[key] = value
        if "reference_deal_terms" in ref:
            terms = decode(ref["reference_deal_terms"], changes, "terms")
            if not isinstance(terms,dict):
                raise ValueError("Invalid reference terms")
            ref["reference_deal_terms"] = {}
            for k,v in terms.items():
                if k not in TERMS:
                    raise ValueError(f"Unknown reference term {k}")
                if v is not None and not isinstance(v,str):
                    changes.append(f"reference {k}: {type(v).__name__} to text")
                    v = json.dumps(v,ensure_ascii=False,allow_nan=False)
                ref["reference_deal_terms"][k] = v
        results.append(ref)
    if seen != set(mapping):
        raise ValueError("Missing reference ID in labeled batch")
    return results


def process(row, index, fallback, creators, ids, seen, audit):
    changes = audit["changes"]
    row = decode(row,changes,"row")
    if not isinstance(row, dict):
        raise ValueError("Expected row object")
    source, target = unpack(row,changes)
    raw_date = pick(source,"as_of","evaluation_date","current_date",default=row.get("as_of") or fallback)
    raw_profiles = decode(source.get("creators"),changes,"creators") or [
        decode(pick(source,"creator","creator_profile","profile"),changes,"profile")]
    raw_threads = decode(source.get("threads"),changes,"threads")
    if raw_threads is None:
        t = decode(pick(source,"thread","email_thread","conversation", default=source),changes,"thread")
        raw_threads = [{**source,"messages":t} if isinstance(t,list) else t]
    if isinstance(raw_threads,dict):
        raw_threads = [raw_threads]
        changes.append("single thread to list")
    if isinstance(raw_profiles,dict):
        raw_profiles = [raw_profiles]
        changes.append("single creator to list")
    objects(raw_threads,"threads")
    objects(raw_profiles,"creators")
    if len(raw_profiles)==1 and pick(raw_profiles[0],"id","creator_id") is None:
        external = {str(t["creator_id"]) for t in [source,*raw_threads] if t.get("creator_id") is not None}
        if len(external)>1:
            raise ValueError("One anonymous profile references multiple creators")
        if external:
            raw_profiles = [{**raw_profiles[0],"id":external.pop()}]
            changes.append("linked missing creator ID from thread")
    local, profiles = {}, {}
    for c in raw_profiles:
        p = profile(c,changes)
        old = p["id"]
        if old in local:
            raise ValueError("Ambiguous creator ID within row")
        if old in creators and creators[old] != p:
            p["id"] = unique(old,creators.keys()|profiles.keys(),index)
            changes.append("renamed conflicting creator ID")
        elif old in profiles:
            raise ValueError("Ambiguous generated creator ID")
        local[old] = p
        profiles[p["id"]] = p
        audit["creator_ids"][old] = p["id"]
    batch, fingerprints, mapping = [], set(), {}
    for t in raw_threads:
        raw_when = t.get("as_of") or raw_date
        if not t.get("as_of") and not pick(source,"as_of","evaluation_date","current_date") and not row.get("as_of"):
            changes.append("used supplied evaluation date")
        when = timestamp(raw_when)
        day = when.date().isoformat()
        if raw_when != day:
            changes.append("normalized evaluation timestamp")
        default_id = pick(source,"thread_id",default=pick(row,"thread_id","id"))
        tid = pick(t,"thread_id","id", default=default_id)
        if tid is None:
            tid = f"row-{index}-{len(batch)+1}"
            changes.append("generated thread ID")
        old = identifier(tid,changes,"thread.id")
        if old in mapping:
            raise ValueError("Ambiguous thread ID within row")
        tid = unique(old,ids|set(mapping.values()),index)
        if tid != old:
            changes.append("renamed reused thread ID and remapped reference")
        mapping[old] = tid
        audit["thread_ids"][old] = tid
        cid = identifier(pick(t,"creator_id",default=next(iter(local)) if len(local)==1 else None),changes,"creator_id")
        if cid not in local:
            raise ValueError("Unknown creator")
        raw = decode(pick(t,"messages","emails","history"),changes,"messages")
        if "category" in t or "priority" in t:
            changes.append("excluded answer fields embedded in thread")
        brand = pick(t,"brand","brand_name",default=pick(source,"brand","brand_name"))
        if brand is None:
            senders = {pick(m,"sender","from","sender_name") for m in objects(raw,"messages")
                       if m.get("role")=="brand"} - {None}
            if len(senders)==1:
                brand = senders.pop()
                changes.append("used supplied sender as conversation label")
            else:
                brand = "Unspecified brand"
                changes.append("missing brand marked unspecified")
        brand = require_string(brand,"brand")
        subject = pick(t,"subject","subject_line",default=pick(source,"subject","subject_line"))
        if subject is None:
            subject = "(No subject)"
            changes.append("missing subject marked unspecified")
        history = messages(raw,local[cid],brand,when, bool(re.search(r"[T ]\d\d:",raw_when)),changes)
        fingerprint = tuple((m["role"]," ".join(require_string(m["body"],"body",50000,True).casefold().split())) for m in history)
        fingerprint = (brand.casefold(),local[cid]["name"].casefold(),fingerprint)
        if fingerprint in seen or fingerprint in fingerprints:
            raise ValueError(f"Repeated conversation, first row {seen.get(fingerprint,index)}")
        fingerprints.add(fingerprint)
        batch.append(dict(id=tid,creator_id=local[cid]["id"],brand=brand,as_of=day,messages=history,
                          subject=subject))
    normalize({"as_of":None,"creators":list(profiles.values()),"threads":batch})
    refs = read_references(target,mapping,changes)
    json.dumps(refs,ensure_ascii=False,allow_nan=False).encode("utf-8")
    # Commit only once all threads and references within the record are valid.
    creators.update(profiles)
    ids.update(mapping.values())
    seen.update(dict.fromkeys(fingerprints,index))
    return batch,refs


def ingest(rows, as_of=None, provenance="Unreviewed external export"):
    creators, ids, seen, threads, labels, audits = {}, set(), {}, [], [], []
    for index,row in enumerate(rows,1):
        audit = dict(row=index,creator_ids={},thread_ids={},changes=[])
        audits.append(audit)
        try:
            batch, refs = process(row,index,as_of,creators,ids,seen,audit)
            threads.extend(batch)
            labels.extend(refs)
            audit["status"] = "repaired" if audit["changes"] else "accepted"
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError) as exc:
            audit.update(status="rejected",reason=str(exc))
        audit["changes"] = list(dict.fromkeys(audit["changes"]))
    dates = {t["as_of"] for t in threads}
    report = dict(provenance=provenance,records=len(rows),status_counts=dict(Counter(a["status"] for a in audits)),
                  threads=len(threads),creators=len(creators),evaluation_dates=len(dates),labels=len(labels),
                  categories=dict(Counter(l["category"] for l in labels)),
                  changes=dict(Counter(c for a in audits if a["status"]!="rejected" for c in a["changes"])),rows=audits)
    data = dict(as_of=next(iter(dates)) if len(dates)==1 else None,creators=list(creators.values()),threads=threads)
    if threads:
        normalize(data)
    return data,dict(provenance=provenance,labels=labels),report


def convert(rows, as_of=None, provenance="Unreviewed external export"):
    inputs,labels,report = ingest(rows,as_of,provenance)
    for row in report["rows"]:
        if row["status"]=="rejected":
            raise ValueError(f"Row {row['row']}: {row['reason']}")
    if not inputs["threads"]:
        raise ValueError("No threads found")
    return inputs, labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="Per-row audit, defaults to OUTPUT.audit.json")
    parser.add_argument("--strict", action="store_true", help="Abort on rejections after writing the audit")
    parser.add_argument("--scenarios", choices=("spam","stalled","matched"),
                        help="Join labels by ID and audit each scenario independently")
    parser.add_argument("--as-of", help="Fallback only for missing dates")
    parser.add_argument("--provenance")
    args = parser.parse_args()
    try:
        report_path = args.report or args.output.with_suffix(".audit.json")
        if len({p.resolve() for p in (args.source,args.output,args.labels,report_path)}) != 4:
            raise ValueError("Source, output, labels and report paths must differ")
        rows = read_rows(args.source)
        origin = args.provenance or f"{args.source.name} (unreviewed)"
        if args.scenarios:
            from app.scenarios import flatten
            inputs, labels, report = flatten(rows, args.scenarios, origin)
        else:
            inputs, labels, report = ingest(rows, args.as_of, origin)
        report["sha256"] = hashlib.sha256(args.source.read_bytes()).hexdigest()
        encoded = [json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+"\n" for v in (report,inputs,labels)]
        atomic_write(report_path,encoded[0])
        print(f"{report['threads']} threads, {report['labels']} labels. {report['status_counts']}. See {report_path}",file=sys.stderr)
        if not inputs["threads"] or (args.strict and (report["status_counts"].get("rejected") or report.get("scenarios",{}).get("rejected"))):
            raise ValueError("No usable rows or strict mode rejection. Existing data files preserved.")
        atomic_write(args.output,encoded[1])
        atomic_write(args.labels,encoded[2])
    except (OSError, ValueError, csv.Error, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
