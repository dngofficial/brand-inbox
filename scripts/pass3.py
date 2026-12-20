"""Rebuild the Pass 3 benchmark and dashboard without consulting any predictions."""
import hashlib
from app.importer import read_rows
from app.scenarios import flatten
from app.loader import normalize
from scripts.build_passes import DATA, merge, normalized, overlap, save
from scripts.evaluate import load

# Fixed before changing inference. Reserve entire source rows with disjoint identities.
RESERVED = {"A": {2, 5, 7, 9, 11, 17, 21, 26, 33, 38}, "B": {7, 10, 12, 16, 17, 30, 39, 40}}


def write(folder, **files):
    path = DATA / folder
    path.mkdir(exist_ok=True, parents=True)
    for name, content in files.items():
        save(path / (name + ".json"), content)


def select(data, labels, ids, title):
    threads = [t for t in data["threads"] if t["id"] in ids]
    creators = {t["creator_id"] for t in threads}
    inputs = dict(as_of=None, threads=threads, creators=[c for c in data["creators"] if c["id"] in creators])
    refs = [l for l in labels["labels"] if l["thread_id"] in ids]
    if len(threads)!=len(ids) or len(refs)!=len(ids):
        raise ValueError("Incomplete split")
    normalize(inputs)
    return inputs, dict(labels=refs, provenance=title)


def check_split(dev, hold):
    names = lambda d: {normalized(c["name"].split(" (")[0]) for c in d["creators"]}
    brands = lambda d: {normalized(t["brand"]) for t in d["threads"]}
    ids = {t["id"] for t in hold["threads"]}
    if (names(dev) & names(hold) or brands(dev) & brands(hold)
            or ids & {t["id"] for t in dev["threads"]}):
        raise ValueError("Shared creator, brand or ID across evaluation splits")
    check = overlap(dev, hold)
    pairs = check["exact_conversations"] + [p["threads"] for p in check["possible_duplicates"]]
    if any(ids.intersection(pair) for pair in pairs):
        raise ValueError("Duplicate or similar held-out conversation")


def integrate(earlier):
    new = []
    audit = {}
    for key, sub, mode in (("A","spam","spam"), ("B","followups","stalled")):
        folder = "pass3/" + sub
        path = DATA / folder / "source.json"
        inputs, labels, report = flatten(read_rows(path), mode, f"Adaption Pass 3 {sub}, synthetic")
        report["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        audit[key] = report
        new.append((inputs, labels, report))
        write(folder, inputs=inputs, labels=labels, audit=report)
    all_data, refs, report = merge([*earlier, *new])
    sources = report["sources"]
    ids = {i for i,s in sources.items() if s["batch"]==3}
    reserved = {i for i in ids if sources[i]["row"] in RESERVED[sources[i]["export"]]}
    if {(sources[i]["export"],sources[i]["row"]) for i in reserved} != {
            (key,n) for key,rows in RESERVED.items() for n in rows}:
        raise ValueError("Reserved rows missing. Review the split before proceeding.")
    title = "Adaption Pass 3, synthetic"
    write("inbox", inputs=all_data, labels=refs, audit=report)
    audit["mapping"] = {i:s for i,s in sources.items() if i in ids}
    audit["reserved_ids"] = sorted(reserved)
    data, labels = select(all_data, refs, ids, title)
    write("pass3", inputs=data, labels=labels, audit=audit)
    dev, dl = select(all_data, refs, set(sources)-reserved, "Development, passes 1–3")
    hold, hl = select(all_data, refs, reserved, title+" held-out rows and synthetic controls")
    for key in ("threads","creators"):
        hold[key].extend(load(DATA/"controls/inputs.json")[key])
    hl["labels"].extend(load(DATA/"controls/labels.json")["labels"])
    normalize(hold)
    check_split(dev,hold)
    for group in ("check2","blind","final","unseen"):
        check_split(load(DATA/group/"inputs.json"),hold)
    write("development", inputs=dev, labels=dl)
    write("heldout", inputs=hold, labels=hl)
    print("Pass 3",len(ids),"inbox",len(sources),"development",len(dev["threads"]),"held out",len(hl["labels"]))
