"""Bundle the examples into examples/index.json for the KG browser, and check their KG references.

For each example folder: example.json (query, reasoning steps, pitfalls, gaps),
and kg_guided.py, the reference code. Each reasoning step S<n> is linked to the code lines marked
"# [S<n>]"; every KG id named in the steps or the code is checked against grounded-kg/ and
derived/. Unknown ids stop the build.

    python examples/build_index.py
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
load = lambda p: json.loads(p.read_text(encoding="utf-8"))

concepts = {c["id"] for c in load(REPO / "grounded-kg/concepts.json")["concepts"] + load(REPO / "grounded-kg/waterbody/concepts.json")["concepts"]}
edges = {e["id"] for e in load(REPO / "grounded-kg/edges.json")["edges"] + load(REPO / "grounded-kg/waterbody/edges.json")["edges"]}
rules = {r["id"] for r in load(REPO / "derived/rules.json")["rules"]}
signals = {s["id"] for s in load(REPO / "derived/signals.json")["signals"]}
indicators = {i["id"] for i in load(REPO / "grounded-kg/indicators.json")["indicators"]}
KNOWN = concepts | edges | rules | signals | indicators


def kind(ref: str) -> str:
    return ("rule" if ref in rules else "edge" if ref in edges else "concept" if ref in concepts
            else "signal" if ref in signals else "indicator" if ref in indicators else "unknown")


def code_refs(code: str) -> list[str]:
    """KG ids named in string literals or comments of the code."""
    found = set(re.findall(r"\b[eow]\d{3}\b", code))
    for lit in re.findall(r"[\"']([a-z_][a-z0-9_.]+)[\"']", code):
        if lit in KNOWN:
            found.add(lit)
    return sorted(found)


out, problems = [], []
for d in sorted(p for p in HERE.iterdir() if (p / "example.json").exists()):
    ex = load(d / "example.json")
    ref = d / "kg_guided.py" if (d / "kg_guided.py").exists() else d / "reference.py"
    kgc = ref.read_text(encoding="utf-8")
    lines = kgc.splitlines()
    marks = {}
    for i, line in enumerate(lines, 1):
        m = re.search(r"#\s*\[(S\d+)\]", line)
        if m:
            marks.setdefault(m.group(1), i)
    order = sorted(marks.items(), key=lambda kv: kv[1])
    for sid in set(marks) - {s["id"] for s in ex["steps"]}:
        problems.append(f"{d.name}: code marker '# [{sid}]' has no step in example.json")
    for s in ex["steps"]:
        if s["id"] not in marks:
            problems.append(f"{d.name}: step {s['id']} has no '# [{s['id']}]' marker in {ref.name}")
            continue
        start = marks[s["id"]]
        nxt = [ln for _, ln in order if ln > start]
        s["lines"] = [start, (nxt[0] - 1) if nxt else len(lines)]
    refs_steps = sorted({r for s in ex["steps"] for r in s.get("kg", [])} | {r for b in ex.get("pitfalls", []) for r in b.get("kg", [])}
                        | {r for g in ex.get("gaps", []) for r in g.get("kg", [])})
    refs_code = code_refs(kgc)
    for r in refs_steps + refs_code:
        if r not in KNOWN:
            problems.append(f"{d.name}: unknown KG id {r!r} in example.json")
    ex["kg_refs"] = {r: kind(r) for r in sorted(set(refs_steps) | set(refs_code))}
    ex["code_kg"] = kgc
    ex["folder"] = f"examples/{d.name}"
    ex["reference_file"] = ref.name
    ex.setdefault("route", "kg_and_data")
    out.append(ex)

if problems:
    print("\n".join(problems), file=sys.stderr)
    # Missing # [Sn] markers are warnings after the core-seft rewrite; unknown ids still fail.
    fatal = [p for p in problems if "unknown KG id" in p]
    if fatal:
        sys.exit(1)
order = ["o5_krishna_wells_2022", "p5_godavari_water_stress", "o3_krishna_godavari_health", "e5_luni_similar_recovery",
         "o2_barmer_briefing", "p2_nashik_groundwater_change", "p3_nashik_slope_cropping", "p7_barmer_seasonal_water",
         "d1_pune_social_profile"]
out.sort(key=lambda e: order.index(e["id"]) if e["id"] in order else 99)
meta = {"about": "Reference code on core-seft tables (coredata.table): kg_guided.py, written with the grounded KG, for queries that need the KG "
                 "to decide what to compute; reference.py for data-only queries that control for routing and code generation. "
                 "Compared with code an LLM writes. The reference is not ground truth.",
        "columns_status": load(HERE / "columns.json")["status"],
        "methodology_reference": (HERE / "METHODOLOGY.md").read_text(encoding="utf-8"),
        "methodology_llm": (HERE / "llm" / "METHODOLOGY.md").read_text(encoding="utf-8")}
(HERE / "index.json").write_text(json.dumps({"_meta": meta, "examples": out}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"index.json: {len(out)} examples, {sum(len(e['kg_refs']) for e in out)} KG references, all known")
