"""The question loop with a scripted fake model (no Ollama): each route, the place rules, repair and
regeneration, output checks. Checks the plumbing, not the quality of any model."""
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "llm")]
import kg_assist as ka  # noqa: E402
from kglens import KG  # noqa: E402

QUERIES = {"t1": "How does drought affect hard-rock areas?", "t2": "How does drought affect areas like eastern Maharashtra?",
           "t3": "Which micro-watersheds have the worst decline?", "t4": "Tomato prices in Pune?",
           "d1": "Groundwater balance in Baramati and the price of drilling?", "k1": "A briefing for Barmer."}
ROUTES = {
    "t1": {"kind": "kg_only", "scope": "in", "places": []},
    "t2": {"kind": "kg_only", "scope": "in", "places": [{"named": "eastern Maharashtra", "role": "example"}]},
    "t3": {"kind": "data_only", "scope": "in", "places": []},
    "t4": {"kind": "out_of_scope", "scope": "out", "places": [{"named": "Pune", "role": "subject"}]},
    "d1": {"kind": "data_only", "scope": "partly", "places": [{"named": "Baramati", "role": "subject"}], "missing": ["drilling price"]},
    "k1": {"kind": "kg_and_data", "scope": "in",
           "places": [{"named": "Barmer", "role": "subject", "contexts": {"rainfall": "semi_arid", "aquifer": "alluvium"}}]},
}
BAD = 'import coredata as cd\nimport polars as pl\nt = cd.table("Barmer")\nprint(t.with_column(pl.col("rainfall")))\n'
GOOD = ('import coredata as cd\nimport polars as pl\nt = cd.table("{p}")\ncd.need(t, "precip_mean", "ctx_aquifer")\n'
        'print(t.group_by("ctx_aquifer").agg(pl.col("precip_mean").mean(), pl.len()))\n'
        'print(t.select(pl.col("precip_mean").mean().alias("mean"), pl.col("precip_mean").max().alias("max"), pl.col("precip_mean").min().alias("min")))\n')


def fake(self, key, system, user, json_mode=False, schema=None, timeout=None, max_tokens=None):
    qid, st = key.split(".", 1)
    if st == "route":
        return json.dumps(ROUTES[qid])
    if st.startswith("declare"):
        enum = schema["properties"]["tables"]["items"]["properties"]["place"]["enum"]
        return json.dumps({"tables": [{"place": enum[0], "grain": "entity"}], "columns": ["precip_mean", "ctx_aquifer"]})
    if st == "plan":
        return json.dumps({"queries": [{"type": "enumerate_causes", "params": {"concept": "agricultural_drought"}}]})
    if st.startswith("code_"):
        return "```python\n" + (BAD if qid == "k1" else GOOD.format(p="Baramati")) + "```"
    if st.startswith("repair_"):
        return "```python\n" + BAD + "```"              # the same error again: the next round regenerates
    if st.startswith("regenerate_"):
        assert "avoid" in user.lower()
        return "```python\n" + GOOD.format(p="Barmer") + "```"
    return f"answer for {st}"


ka.LLM.__call__ = fake
out = pathlib.Path(tempfile.mkdtemp())
args = ka.parse_cli(["--backend", "files", "--out", str(out)])
args.context_tokens = 16384
kg = KG(verbose=False)
got = {}
for qid in ROUTES:
    got[qid] = ka.run_question(kg, ka.LLM(args, out), {"id": qid, "query": QUERIES[qid]}, args, out)

assert got["t1"]["route"]["kind"] == "kg_only" and set(got["t1"]["answers"]) == {"llm_baseline", "llm_kg"} and not got["t1"].get("code_baseline")
assert got["t2"]["follow_up"] and got["t2"]["route"]["examples"] == ["eastern Maharashtra"]
assert got["t3"]["status"] == "needs_place" and "Which place" in got["t3"]["answer"]
assert got["t4"]["status"] == "out_of_scope" and not got["t4"]["stages"][1:]
d1 = got["d1"]
assert d1["route"]["kind"] == "data_only" and "code_kg" not in d1 and d1["outputs"]["llm_baseline"]["exit"] == 0
assert d1["output_checks"]["llm_baseline"]["places"] == ["Baramati"]
k1 = got["k1"]
assert k1["route"]["places"][0]["kind"] == "stand_in"
assert [c.get("next") for c in k1["checks"]["code_kg"]][:2] == ["repair", "regenerate"] and k1["outputs"]["llm_kg"]["exit"] == 0
print("ok: kg_only, needs_place, out_of_scope, data_only (partly), kg_and_data with a stand-in, repair then regenerate")

# the rewrite gets one repair of its own
BAD2 = 'import coredata as cd\nimport polars as pl\nt = cd.table("Pune")\nprint(t.select(pl.col("no_such_col")))\n'
seq = iter([BAD, BAD2, GOOD.format(p="Pune")])        # repair 1 (same error) -> rewrite (new error) -> repair of the rewrite
rec = {"id": "r1", "code_x": BAD}
res = ka.check_and_repair(lambda *a, **k: "```python\n" + next(seq) + "```", rec, "code_x", "q", out, 120, rounds=2, decl=None,
                          places_txt="", places=["Pune", "Barmer"], env={},
                          regenerate=lambda k, h: "```python\n" + next(seq) + "```")
assert res["exit"] == 0 and [c.get("next") for c in rec["checks"]["code_x"]] == ["repair", "regenerate", "repair", None], rec["checks"]["code_x"]
print("ok: a rewrite that still fails gets one repair")

# a script that ran but is flat by year is repaired; if the repairs break it, the version that ran is kept
FLAT = ('import coredata as cd\nimport polars as pl\nt = cd.table("Pune", grain="year")\n'
        'print(t.group_by("year").agg(pl.col("dg_mean").mean()).sort("year"))\n')
rec = {"id": "r2", "code_x": FLAT}
res = ka.check_and_repair(lambda *a, **k: "```python\n" + BAD2 + "```", rec, "code_x", "q", out, 120, rounds=1, decl=None,
                          places_txt="", places=["Pune"], env={}, regenerate=lambda k, h: "```python\n" + BAD2 + "```")
log = rec["checks"]["code_x"]
assert log[0]["issues"][0]["kind"] == "constant" and log[-1]["round"] == "kept" and res["exit"] == 0 and rec["code_x"] == FLAT, log
print("ok: a flat per-year result is sent for repair; a repair that breaks a script that ran is undone")

# answer comparison: measured metrics and a (fake) blind judge over the run written above
import compare_answers as ca  # noqa: E402
judge_llm = lambda key, system, user, **k: json.dumps({"A": {"grounding": 4, "logic": 3, "coverage": 4, "limits": 2},
                                                        "B": {"grounding": 5, "logic": 4, "coverage": 4, "limits": 4},
                                                        "stronger": "B", "why": "Answer B ties the numbers to the KG."})
cdir = pathlib.Path(tempfile.mkdtemp())
for r in got.values():
    (cdir / f"{r['id']}.json").write_text(json.dumps(r))
cmp_ = ca.compare(cdir, judge_llm)
assert {"kg_and_data", "kg_only"} <= set(cmp_["summary"]), cmp_["summary"]
j = next(r["judge"] for r in cmp_["questions"] if r["id"] == "k1")
assert j["stronger"] in ("llm_kg", "llm_baseline") and j[j["stronger"]]["logic"] == 4
assert "| k1 |" in ca.markdown(cmp_)
print("ok: answer comparison, measured and judged (labels mapped back from the shuffled order)")

# the comparison is a step of each question, and the example sets
assert "comparison" in got["k1"] and "llm_kg" in got["k1"]["comparison"] and any(s_["stage"] == "judge" for s_ in got["k1"]["stages"])
pri = ka.load_questions(ka.parse_cli(["--set", "examples"]))
allq = ka.load_questions(ka.parse_cli(["--set", "examples", "--examples", "all"]))
assert len(pri) == 9 and len(allq) > len(pri) and any(q["id"].startswith("k1_") for q in allq), (len(pri), len(allq))
print(f"ok: comparison logged per question; {len(pri)} priority examples, {len(allq)} in all")

# routing: kg_and_data with no place -> answered from the KG with a request for a place; generic words are not places;
# an uncached place with a profile, or a KG concept, brings an out-of-scope call back; the stored profile wins
import route as R  # noqa: E402
d = R.decide({"kind": "kg_and_data", "scope": "in", "places": [{"named": "upstream micro-watersheds", "role": "subject"}]},
             "What happens downstream when farmers in upstream micro-watersheds irrigate more?")
assert d["kind"] == "kg_only" and d.get("data_needs_place") and "name a place" in d["follow_up"], d
d = R.decide({"kind": "data_only", "scope": "out", "places": [], "missing": ["Deccan plateau"]},
             "Show me the trend in soil moisture in the Deccan plateau over the last 5 years.")
assert d["kind"] == "kg_and_data" and d["places"][0]["resolved"], d
assert R.decide({"kind": "out_of_scope", "scope": "out", "places": [], "missing": ["tomato prices"]},
                "What will tomato prices be in Pune next month?")["kind"] == "out_of_scope"
d = R.decide({"kind": "data_only", "scope": "in", "places": [{"named": "Nashik", "role": "subject", "contexts": {"gw_category": "over_exploited"}}]},
             "Find all over-exploited microwatersheds in Nashik.")
assert d["places"][0]["resolved"] and "support/places.json" in d["places"][0]["note"], d
print("ok: routing: no-place KG questions, generic words, back in scope, stored profiles")
