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
    "t3": {"kind": "kg_and_data", "scope": "in", "places": []},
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
