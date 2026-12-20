import os
from time import perf_counter
from .llm import ChatProvider
from .commercial import apply_comparison
from dataclasses import asdict
from pathlib import Path
from .loader import strict_json, normalize
from .providers import FixtureProvider, AdaptionProvider

ROOT = Path(__file__).resolve().parents[1]
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


def provider_for(name, model=None):
    if name == "fixture":
        return FixtureProvider()
    if name == "adaption":
        return AdaptionProvider(model)
    if name == "openai":
        return ChatProvider("openai", model)
    raise ValueError(f"Unknown provider: {name}")


def analyze_normalized(creators, threads, as_of, provider, *, progress=None):
    start = perf_counter()
    rows = []
    for index, thread in enumerate(threads, start=1):
        if progress is not None:
            progress(index, len(threads), thread.id)
        creator = creators[thread.creator_id]
        result = provider.analyze(creator, thread, thread.as_of or as_of)
        if result.thread_id != thread.id:
            raise ValueError("Provider returned the wrong thread ID")
        result, comparison = apply_comparison(result, creator, thread)
        rows.append({"thread": asdict(thread), "creator": asdict(creator),
                     "result": {**asdict(result), "compensation": comparison}})
    rows.sort(key=lambda row: PRIORITY_ORDER[row["result"]["priority"]])
    return {"provider": getattr(provider, "name", "fixture"), "model": getattr(provider, "model", None),
            "usage": getattr(provider, "usage", None), "elapsed_ms": round(1000 * (perf_counter()-start), 2),
            "creators": [asdict(c) for c in creators.values()], "as_of": as_of, "items": rows}


def analyze_input(raw, provider, *, progress=None):
    return analyze_normalized(*normalize(raw), provider, progress=progress)


def analyze_inbox(dataset=None, provider=None):
    dataset = Path(dataset or os.environ.get("INBOX_DATASET", ROOT / "data/demo.json"))
    provider = provider or provider_for(os.environ.get("INBOX_PROVIDER", "fixture"))
    raw = strict_json(dataset.read_text(encoding="utf-8-sig"))
    data = analyze_input(raw,provider)
    sources = raw.get("sources")
    if isinstance(sources,dict):
        for item in data["items"]:
            ref = sources.get(item["thread"]["id"])
            if isinstance(ref,dict) and all(type(ref.get(k)) is int and ref[k]>0 for k in ("batch","row")):
                item["source"] = {"batch":ref["batch"],"row":ref["row"]}
                if ref.get("export") in ("A","B") and type(ref.get("position")) is int:
                    item["source"].update(export=ref["export"], position=ref["position"])
    return data
