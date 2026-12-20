"""Import labeled per-thread rows, keeping roster context and references out of inference."""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import re

from .importer import decode, identifier, ingest, objects, pick, strict_json, unpack
from .loader import normalize
from .policy import CLOSED, finished_reply, plain, wait_requested


def opaque(kind, *values):
    raw = json.dumps(values, ensure_ascii=False, sort_keys=True).encode()
    return kind + "-" + hashlib.sha256(raw).hexdigest()[:20]


def extract(row, changes):
    row = decode(row, changes, "row")
    if not isinstance(row, dict):
        raise ValueError("Expected an object")
    text = row.get("enhanced_prompt")
    if isinstance(text, str):
        # Admit only a recognized wrapper and one complete, strictly parsed object.
        prefix = "Here is the dataset context for my creator email management workflow: "
        if text.startswith(prefix):
            _, end = json.JSONDecoder().raw_decode(text, len(prefix))
            if not re.fullmatch(r"\. Based on this data,[^{}\[\]]+", text[end:], re.S):
                raise ValueError("Ambiguous context wrapper")
            text = text[len(prefix):end]
            changes.append("removed context introduction and trailing task")
        # A duplicated closing quote on the last element of an example reply array.
        fixed, count = re.subn(r'("example_replies"\s*:\s*\[[^\[\]{}\n]*?")"(?=\s*\])', r'\1', text)
        if count == 1:
            try:
                strict_json(text)
            except json.JSONDecodeError:
                strict_json(fixed)
                text = fixed
                changes.append("removed one duplicate quote at end of example list")
        row = dict(row, enhanced_prompt=text)
    source, completion = unpack(row, changes)
    if isinstance(completion, dict) and "labels" in completion:
        shared = {k:completion[k] for k in ("reference_reply","reference_deal_terms","reference_action",
                                           "thread_id","creator_id") if k in completion}
        completion = decode(completion["labels"], changes, "labels")
        if shared:
            group = [completion] if isinstance(completion, dict) else objects(completion, "labels")
            if len(group) != 1 or any(k in group[0] and group[0][k]!=v for k,v in shared.items()):
                raise ValueError("Ambiguous shared references")
            completion = [{**shared, **group[0]}]
    if isinstance(completion, dict):
        completion = [completion]
    return source, objects(completion, "labels")


def key(record, field, edits):
    return identifier(pick(record, field, "id"), edits, field)


def check_stall(t, edits):
    if "reordered messages by UTC timestamp" in edits:
        raise ValueError("Nonchronological source messages")
    history = t["messages"]
    last = history[-1]
    brand = next((m for m in reversed(history) if m["role"] == "brand"), None)
    if not brand or last["role"] != "creator":
        raise ValueError("Expected creator last after a brand message")
    today = date.fromisoformat(t["as_of"])
    age = (today - date.fromisoformat(last["sent_at"])).days
    if not 7 <= age <= 30:
        raise ValueError("Outside 7–30 day window")
    text = plain(last["body"])
    if re.fullmatch(r"(?i)(?:thank you|thanks|ok(?:ay)?|got it|noted|received|sounds good)(?: so much)?[!. ]*", text):
        raise ValueError("Acknowledgment without pending request")
    if (CLOSED.search(text) or CLOSED.search(plain(brand["body"])) or finished_reply(text)
            or (re.search(r"(?i)\b(?:will|I'll|I’ll) (?:circle back|review|respond|get back to you)\b", text)
                and "?" not in text)
            or wait_requested(plain(brand["body"]), today)):
        raise ValueError("No current brand response due")
    return age


def one(source, thread, ref, profiles, item, mode):
    edits = item["changes"]
    cid = thread.get("creator_id")
    item["source_creator_id"] = cid
    if cid in (None, ""):
        if sum(map(len, profiles.values())) != 1:
            raise ValueError("Missing creator link in multi-profile roster")
        cid = next(iter(profiles))
        edits.append("linked sole creator to missing thread creator_id")
    cid = identifier(cid, edits, "creator_id")
    if len(profiles.get(cid, [])) != 1:
        raise ValueError("Unknown or ambiguous creator link")
    if "creator_id" in ref and identifier(ref["creator_id"], edits, "creator_id") != cid:
        raise ValueError("Label and thread creators differ")
    profile = dict(profiles[cid][0])
    if isinstance(profile.get("voice"), list):
        if not all(isinstance(x, str) and x.strip() for x in profile["voice"]):
            raise ValueError("Invalid voice descriptors")
        profile["voice"] = ", ".join(profile["voice"])
        edits.append("joined voice descriptors")
    item["profile_id"] = cid
    when = pick(source, "as_of", "evaluation_date", "current_date")
    if when and thread.get("as_of", when) != when:
        raise ValueError("Conflicting evaluation dates")
    raw = dict(as_of=when, creators=[profile], threads=[dict(thread, creator_id=cid)])
    data, refs, audit = ingest([dict(input=raw, completion=ref)])
    event = audit["rows"][0]
    edits.extend(event["changes"])
    if event["status"] == "rejected":
        raise ValueError(event["reason"])
    t, c, label = data["threads"][0], data["creators"][0], refs["labels"][0]
    if mode == "stalled":
        if label["category"] != "follow_up":
            raise ValueError("Unexpected category for stalled export")
        item["inactive_days"] = check_stall(t, edits)
        label.update(stalled=True, abstain=False)
    elif mode == "spam":
        if label["category"] != "spam" or label.get("reference_reply") != "":
            raise ValueError("Inconsistent spam reference")
        label.update(stalled=False, abstain=True)
    # Opaque IDs omit task-coded prefixes, original row positions and category names.
    c["id"] = opaque("c", c)
    t["creator_id"] = c["id"]
    t["id"] = opaque("t", t["brand"], t["subject"], t["messages"], c["id"])
    label.update(thread_id=t["id"], creator_id=c["id"])
    item.update(thread_id=t["id"], creator_id=c["id"])
    return t, c, label


def flatten(rows, mode, provenance="Unreviewed synthetic export"):
    if mode not in ("spam", "stalled", "matched"):
        raise ValueError("Unknown scenario mode")
    profiles, threads, labels, audits, seen = {}, [], [], [], {}
    errors = (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError)
    for n, row in enumerate(rows, 1):
        record = dict(row=n, changes=[], scenarios=[], thread_ids={})
        audits.append(record)
        try:
            source, refs = extract(row, record["changes"])
            creators, groups, targets = defaultdict(list), defaultdict(list), defaultdict(list)
            for c in objects(source["creators"], "creators"):
                creators[key(c, "creator_id", record["changes"])].append(c)
            for pos, t in enumerate(objects(source["threads"], "threads"), 1):
                groups[key(t, "thread_id", record["changes"])].append((pos, t))
            for pos, ref in enumerate(refs, 1):
                targets[identifier(ref.get("thread_id"), record["changes"], "thread_id")].append((pos, ref))
        except errors as exc:
            record.update(status="rejected", reason=str(exc))
            continue
        for tid in dict.fromkeys([*groups, *targets]):
            item = dict(source_thread_id=tid, thread_positions=[p for p,_ in groups[tid]],
                        label_positions=[p for p,_ in targets[tid]], changes=[])
            record["scenarios"].append(item)
            if not targets[tid]:
                item.update(status="unlabeled", reason="No matching label")
                continue
            try:
                if len(groups[tid]) != 1 or len(targets[tid]) != 1:
                    raise ValueError("Missing or ambiguous thread/label join")
                t, c, label = one(source, groups[tid][0][1], targets[tid][0][1], creators, item, mode)
                fingerprint = tuple((m["role"], " ".join(plain(m["body"]).casefold().split()))
                                    for m in t["messages"])
                if fingerprint in seen:
                    raise ValueError(f"Duplicate conversation from row {seen[fingerprint]}")
                seen[fingerprint] = n
                profiles[c["id"]] = c
                threads.append(t)
                labels.append(label)
                record["thread_ids"][tid] = t["id"]
                item["status"] = "accepted"
            except errors as exc:
                item.update(status="rejected", reason=str(exc))
        if not record["thread_ids"]:
            record["reason"] = "No valid matched scenarios. See individual reasons."
        record["status"] = ("rejected" if not record["thread_ids"] else
                            "partial" if any(x["status"] != "accepted" for x in record["scenarios"]) else "accepted")
    data = dict(as_of=None, creators=list(profiles.values()), threads=threads)
    if threads:
        normalize(data)
    scenarios = [s for r in audits for s in r["scenarios"]]
    report = dict(records=len(rows), threads=len(threads), labels=len(labels), provenance=provenance,
                  status_counts=dict(Counter(r["status"] for r in audits)),
                  scenarios=dict(Counter(s["status"] for s in scenarios)),
                  categories=dict(Counter(l["category"] for l in labels)),
                  changes=dict(Counter(ch for item in audits + scenarios for ch in item["changes"])), rows=audits)
    return data, dict(labels=labels, provenance=provenance), report
