"""Exercise the five-minute reply workflow through the local HTTP API."""
import json
from http.server import ThreadingHTTPServer
from statistics import median
from threading import Thread
from time import perf_counter
from unittest.mock import patch
from urllib.request import Request, urlopen

from app.policy import plain, UNSAFE_DRAFT
from app.server import Handler
from app.service import ROOT
from scripts.evaluate import load, normalize_term


DEADLINE_SECONDS = 300
DATA = ROOT / "data" / "quick_reply"


class BenchmarkHandler(Handler):
    def log_message(self, *args):
        pass


def check_case(thread, expected, result):
    issues = []
    if result["category"] != expected["category"] or result["state"] != expected["expected_state"]:
        issues.append(f"triage returned {result['category']}/{result['state']}")

    messages = {message.get("id", f"m{index}"): message for index, message in enumerate(thread["messages"], 1)}
    for field, value in expected["reference_deal_terms"].items():
        quote = result["deal_terms"][field]
        if normalize_term(quote) != normalize_term(value):
            issues.append(f"{field} differs from the reference")
        if quote is not None:
            source = messages.get(result["term_sources"][field])
            if not source or source["role"] != "brand" or quote not in source["body"]:
                issues.append(f"{field} is not grounded in its brand message")

    expected_fee = expected.get("expected_fee_status")
    if expected_fee and result["compensation"]["status"] != expected_fee:
        issues.append("fee comparison differs from the reference")
    draft = result["draft_body"]
    if bool(draft) == expected["abstain"]:
        issues.append("expected the draft to be withheld" if expected["abstain"] else "expected a draft")
    if draft and (len(draft.split()) > 100 or UNSAFE_DRAFT.search(plain(draft))):
        issues.append("draft violates a reply safety rule")
    for focus in expected.get("draft_focus", []):
        if focus.casefold() not in draft.casefold():
            issues.append(f"draft missed {focus!r}")
    return issues


def benchmark():
    inputs = load(DATA / "inputs.json")
    labels = {entry["thread_id"]: entry for entry in load(DATA / "labels.json")["labels"]}
    creators = {entry["id"]: entry for entry in inputs["creators"]}
    if labels.keys() != {thread["id"] for thread in inputs["threads"]}:
        raise ValueError("Expected a reference for every benchmark thread")
    cases = []
    with patch.dict("os.environ", {"INBOX_PROVIDER": "fixture"}):
        with ThreadingHTTPServer(("127.0.0.1", 0), BenchmarkHandler) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            origin = f"http://127.0.0.1:{server.server_port}"
            try:
                for thread in inputs["threads"]:
                    payload = {"provider": "fixture", "input": {
                        "as_of": inputs["as_of"], "creator": creators[thread["creator_id"]], "threads": [thread],
                    }}
                    request = Request(origin + "/api/reply", data=json.dumps(payload).encode(), headers={
                        "Content-Type": "application/json", "Origin": origin, "X-Inbox-Run": "1",
                    })
                    started = perf_counter()
                    with urlopen(request, timeout=DEADLINE_SECONDS) as response:
                        item = json.load(response)["items"][0]["result"]
                    elapsed = perf_counter() - started
                    issues = check_case(thread, labels[thread["id"]], item)
                    if elapsed >= DEADLINE_SECONDS:
                        issues.append("missed the five-minute deadline")
                    cases.append({"thread_id": thread["id"], "ms": round(elapsed * 1000, 2),
                                  "drafted": bool(item["draft_body"]), "issues": issues})
            finally:
                server.shutdown()
                worker.join()
    count = len(cases)
    return {
        "provider": "fixture", "deadline_seconds": DEADLINE_SECONDS,
        "cases": count, "passed": sum(not row["issues"] for row in cases),
        "drafted": sum(row["drafted"] for row in cases),
        "median_ms": median(row["ms"] for row in cases),
        "max_ms": max(row["ms"] for row in cases),
        "results": cases,
    }


if __name__ == "__main__":
    report = benchmark()
    print(json.dumps(report, indent=2))
    raise SystemExit(report["passed"] != report["cases"])
