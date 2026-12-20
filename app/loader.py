"""Validate the runtime input and pass only known fields to inference."""
import json
import re
from datetime import date
from pathlib import Path
from .contracts import Creator, Message, Thread


def strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Repeated JSON key")
            result[key] = value
        return result

    def invalid(_):
        raise ValueError("Non-finite JSON number")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def require_string(value, name, limit=500, multiline=False):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", value)
            or (not multiline and re.search(r"[\r\n]", value))):
        raise ValueError(f"{name} must be nonempty text up to {limit} characters")
    return value


def text_list(data, name):
    value = data.get(name, [])
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError(f"{name} must be a list of up to 100 strings")
    return tuple(require_string(x, name, 4000, True) for x in value)


def day(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{name} must be YYYY-MM-DD")
    return date.fromisoformat(value)


def objects(values, name):
    if not isinstance(values, list) or not values or not all(isinstance(v, dict) for v in values):
        raise ValueError(f"{name} must be a nonempty list of objects")
    return values


def normalize(raw):
    if not isinstance(raw, dict):
        raise ValueError("Expected a JSON input object")
    as_of = day(raw["as_of"], "as_of") if raw.get("as_of") is not None else None
    single = "creator" in raw
    if single and ("creators" in raw or not isinstance(raw["creator"], dict)):
        raise ValueError("Use one creator object or a creators list")
    raw_creators = [raw["creator"]] if single else raw.get("creators")
    creators = {}
    for c in objects(raw_creators, "creators"):
        cid = require_string(c.get("id", "default" if single else None), "creator.id", 128)
        if cid in creators:
            raise ValueError(f"Duplicate creator ID: {cid}")
        creators[cid] = Creator(
            require_string(c.get("name"), "creator.name"),
            require_string(c.get("niche"), "creator.niche", 2000, True),
            require_string(c.get("voice"), "creator.voice", 2000, True),
            text_list(c, "preferences"), text_list(c, "restrictions"),
            cid, text_list(c, "example_replies"),
        )
    threads, seen = [], set()
    for t in objects(raw.get("threads"), "threads"):
        tid = require_string(t.get("id"), "thread.id", 128)
        if tid in seen:
            raise ValueError(f"Duplicate thread ID: {tid}")
        seen.add(tid)
        cid = require_string(t.get("creator_id", next(iter(creators)) if single else None), "thread.creator_id", 128)
        if cid not in creators:
            raise ValueError(f"Unknown creator {cid} in {tid}")
        when = day(t["as_of"], "thread.as_of") if "as_of" in t else as_of
        if not when or (as_of and when != as_of):
            raise ValueError("Missing or conflicting evaluation date. Use as_of=null for mixed batches.")
        history, ids = [], set()
        for n, m in enumerate(objects(t.get("messages"), "messages"), 1):
            mid = require_string(m.get("id", f"m{n}"), "message.id", 128)
            if mid in ids or m.get("role") not in ("brand", "creator"):
                raise ValueError(f"Duplicate message ID or invalid role in {tid}")
            ids.add(mid)
            sent = day(m.get("sent_at"), "message.sent_at")
            if sent > when or (history and sent < history[-1].sent_at):
                raise ValueError(f"Unsorted or future message in {tid}")
            history.append(Message(
                require_string(m.get("sender"), "message.sender"), m["role"],
                require_string(m.get("body"), "message.body", 50000, True), sent, mid))
        threads.append(Thread(tid, require_string(t.get("brand"), "brand"),
                              require_string(t.get("subject"), "subject"), tuple(history), cid, when))
    return creators, threads, as_of


def load_dataset(path: Path):
    return normalize(strict_json(path.read_text(encoding="utf-8-sig")))
