"""Self-defined Arena candidate interface. Run locally or from an evaluator."""
import argparse
import json
import os
import sys
from .llm import atomic_write
from .loader import strict_json
from pathlib import Path
from .service import analyze_input, provider_for


def make_answers(raw, provider_name="fixture", model=None, report=False):
    provider = provider_for(provider_name, model)
    report_live = report and hasattr(provider, "usage")

    def progress(index, total, thread_id):
        print(f"Analyzing thread {index}/{total} ({thread_id!r})", file=sys.stderr, flush=True)

    try:
        data = analyze_input(raw, provider, progress=progress if report_live else None)
    finally:
        if report_live:
            print(json.dumps({"provider": provider_name, "model": provider.model, **provider.usage}), file=sys.stderr)
    if report:
        print(f"Analyzed {len(data['items'])} threads in {data['elapsed_ms']} ms", file=sys.stderr)
    answers = []
    for rank, row in enumerate(data["items"], start=1):
        r = dict(row["result"])
        r["missing_info"] = list(r["missing_info"])
        r["evidence"] = list(r["evidence"])
        r["creator_id"] = row["creator"]["id"]
        r["as_of"] = row["thread"]["as_of"].isoformat()
        r["rank"] = rank
        r["drafted_reply"] = {"subject": r.pop("draft_subject"), "body": r.pop("draft_body")}
        answers.append(r)
    return {"schema_version": "1.0", "as_of": data["as_of"].isoformat() if data["as_of"] else None,
            "requested_provider": provider_name, "answers": answers}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Input JSON path or - for stdin")
    parser.add_argument("--output", default="answers.json", help="Output file or - for stdout")
    parser.add_argument("--provider", choices=["fixture", "adaption", "openai"], default=os.getenv("INBOX_PROVIDER", "fixture"))
    parser.add_argument("--model", help="Override the model ID for a live provider")
    args = parser.parse_args(argv)
    try:
        if args.input != "-" and args.output != "-" and Path(args.input).resolve() == Path(args.output).resolve():
            raise ValueError("Input and output paths must differ")
        raw = strict_json(sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes())
        answers = make_answers(raw, args.provider, args.model, report=True)
        output = json.dumps(answers, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output == "-":
            sys.stdout.buffer.write(output.encode("utf-8"))
        else:
            path = Path(args.output)
            atomic_write(path, output)
            print(f"Wrote {len(answers['answers'])} answers to {path}.", file=sys.stderr)
        return 0
    except (KeyError, ValueError, TypeError, OSError, RecursionError) as exc:
        print(f"Analysis failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
