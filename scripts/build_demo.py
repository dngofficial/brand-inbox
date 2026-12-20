"""Bundle the selected offline results and reviewer into one HTML file."""
import json
import argparse
from app.providers import FixtureProvider
from app.service import ROOT, analyze_inbox


def build(adaption=False,combined=False,all_passes=False):
    web = ROOT / "web"
    source = "data/adaption/inputs.json" if adaption else "data/demo.json"
    if combined:
        source = "data/combined/inputs.json"
    if all_passes:
        source = "data/inbox/inputs.json"
    data = analyze_inbox(ROOT / source, FixtureProvider())
    data.pop("elapsed_ms")
    snapshot = json.dumps(data, default=str).replace("<", "\\u003c")
    html = (web / "index.html").read_text(encoding="utf-8")
    css = (web / "style.css").read_text(encoding="utf-8")
    js = (web / "app.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
    html = html.replace('<script src="app.js" defer></script>',
                        f'<script id="snapshot" type="application/json">{snapshot}</script><script>{js}</script>')
    output = "Brand_Inbox_Pass1.html" if adaption else "Brand_Inbox_Demo.html"
    if combined:
        output = "Brand_Inbox_Combined.html"
    if all_passes:
        output = "Brand_Inbox_Pass3.html"
    (ROOT / output).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pass1", action="store_true")
    group.add_argument("--combined", action="store_true")
    group.add_argument("--all-passes", action="store_true")
    args = parser.parse_args()
    build(args.pass1,args.combined,args.all_passes)
