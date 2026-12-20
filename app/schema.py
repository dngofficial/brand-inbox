"""One schema for the model request and the local structural checks."""
from .contracts import CATEGORIES, PRIORITIES, STATES, TERMS, Result
from .loader import require_string
from .policy import enforce, subject


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def labels(values):
    return {"type": "string", "enum": list(values)}


TEXT = {"type": "string"}
QUOTE = record(message_id=TEXT, quote=TEXT)
TERM = {"anyOf": [QUOTE, {"type": "null"}]}
SCHEMA = record(
    thread_id=TEXT, category=labels(CATEGORIES), priority=labels(PRIORITIES), state=labels(STATES),
    summary=TEXT, next_action=TEXT, missing_info={"type": "array", "items": TEXT},
    evidence={"type": "array", "items": QUOTE}, needs_review={"type": "boolean"},
    deal_terms=record(**dict.fromkeys(TERMS, TERM)), confidence={"type": ["number", "null"]},
    draft_body=TEXT,
)


def validate(value, schema, path="result"):
    # Only the small JSON Schema subset constructed above.
    if "anyOf" in schema:
        return validate(value, schema["anyOf"][int(value is None)], path)
    kind = schema["type"]
    if kind == "object":
        props = schema["properties"]
        if not isinstance(value, dict) or value.keys() != props.keys():
            raise ValueError(f"Unexpected or missing fields in {path}")
        for key, sub in props.items():
            validate(value[key], sub, path + "." + key)
    elif kind == "array":
        if not isinstance(value, list) or len(value) > 12:
            raise ValueError(f"Invalid list at {path}")
        for v in value:
            validate(v, schema["items"], path + "[]")
    elif kind == "string":
        if path == "result.draft_body" and value == "":
            return
        require_string(value, path, 1500 if path == "result.draft_body" else 600, True)
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"Unknown label at {path}")
    elif kind == "boolean":
        if type(value) is not bool:
            raise ValueError(f"Expected boolean at {path}")
    elif kind == ["number", "null"]:
        if value is not None and (type(value) not in (int, float) or not 0 <= value <= 1):
            raise ValueError("Invalid confidence")
    elif kind != "null" or value is not None:
        raise ValueError(f"Unexpected type at {path}")


def parse_result(data, creator, thread, as_of, provider):
    validate(data, SCHEMA)
    messages = {m.id: m for m in thread.messages}
    evidence = []
    if not 1 <= len(data["evidence"]) <= 3:
        raise ValueError("Expected 1–3 citations")
    for item in data["evidence"]:
        mid, quote = item["message_id"], item["quote"]
        if mid not in messages or quote not in messages[mid].body:
            raise ValueError("Invalid message citation")
        evidence.append(f"{mid} · {quote}")
    terms = data["deal_terms"]
    result = Result(
        data["thread_id"], data["category"], data["priority"], data["summary"],
        data["next_action"], tuple(data["missing_info"]), tuple(evidence), data["needs_review"],
        subject(thread) if data["draft_body"] else "", data["draft_body"], provider,
        {k: entry and entry["quote"] for k, entry in terms.items()}, data["confidence"], data["state"],
        {k: entry and entry["message_id"] for k, entry in terms.items()})
    return enforce(result, creator, thread, as_of)
