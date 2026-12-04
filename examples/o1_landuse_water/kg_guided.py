"""O1 (KG-guided). I'm a researcher studying the impact of land use change on water availability in
peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough
exploratory analysis.

"Thorough" is defined by the KG: every causal path from a land-use concept to a water concept is
listed, every edge on those paths is tested on the data in the context where it applies, and the
paths the data cannot test are named. This is helper problem H4 (testing edges on the CoRE panel)
driven by a user's question.
Run:  python kg_guided.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--states", default="Maharashtra,Karnataka,Telangana,Andhra Pradesh,Tamil Nadu,Kerala,Goa")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] Map the two phrases to KG concepts.
LAND = ["deforestation", "tree_cover", "urban_conversion", "cropping_intensity"]
WATER = ["groundwater_storage", "surface_water_storage"]
for c in LAND + WATER:
    kg.concept(c, why="land use" if c in LAND else "water availability")

# [S2] Every causal path from land use to water, up to four edges.
paths = [(s, d, p) for s in LAND for d in WATER for p in kg.paths(s, d, max_hops=4)]
edges_on_paths = {e["id"]: e for _, _, p in paths for e in p}
for s, d, p in paths:
    print(f"path {s} -> {d}: {', '.join(e['id'] for e in p)}  (sign {({1: '+', -1: '-', 0: 'unclear'})[kg.path_sign(p)]})")
for eid in edges_on_paths:
    kg.edge(eid, why="on a land-use to water path")

# [S3] How each concept on those paths is observed; concepts with no indicator make their edges untestable.
concepts = sorted({c for e in edges_on_paths.values() for c in (e["from"], e["to"])})
obs = {c: kg.observed_by(c) for c in concepts}
pick = {c: (o[0]["to"] if o else None) for c, o in obs.items()}
# An accumulation edge links a flow to the CHANGE in a stock, so its stock end is read through a
# trend indicator where the KG has one (e.g. o044 tree_slope_pp for tree cover).
trend = {c: next((x["to"] for x in o if "slope" in x["to"] or "trend" in x["to"]), None) for c, o in obs.items()}

aoi = AoI(args.data, **kg.scope_kwargs(state=args.states.split(",")))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
inds = sorted({i for i in list(pick.values()) + list(trend.values()) if i} | {"aquifer_class", "soge_class", "n_canals", "rain_norm", "f_hill", "f_plain"})
table = kg.add_contexts(kg.indicator_table(annual, static, inds), dims=("aquifer", "canal", "rainfall", "terrain"))

# [S4] Test each edge where both ends are observed, within the context class it applies in
#      (applies_in), or in every class of the dimension its context effects name.
rows = []
for eid, e in edges_on_paths.items():
    x = pick.get(e["from"])
    y = (trend.get(e["to"]) or pick.get(e["to"])) if e["kind"] == "accumulation" else pick.get(e["to"])
    if not x or not y:
        rows.append({"edge": eid, "context": "-", "n": 0, "r": None, "verdict": "untestable: " + ("no indicator for " + (e["from"] if not x else e["to"]))})
        continue
    sign_x = next(o for o in obs[e["from"]] if o["to"] == x)["sign"]
    sign_y = next(o for o in obs[e["to"]] if o["to"] == y)["sign"]
    flip = (1 if sign_x == "+" else -1) * (1 if sign_y == "+" else -1)
    groups = [("all", table)]
    for ctx in kg.contexts_of(e):
        dim = ctx.split(".")[1].split()[0] if ctx.startswith("ctx.") else None
        if dim and f"ctx_{dim}" in table.columns:
            groups = [(f"{dim}={k[0]}", g) for k, g in table.group_by([f"ctx_{dim}"])]
    for label, g in groups:
        d = g.select(x, y).drop_nulls()
        r = d.select(pl.corr(x, y, method="spearman")).item() if d.height >= 10 else None
        r_concept = None if r is None else r * flip   # undo the indicators' orientation
        verdict = kg.check_sign(r_concept, e, label=f"{eid} [{label}]")
        rows.append({"edge": eid, "context": label, "n": d.height, "r": r_concept, "verdict": verdict})
res = pl.DataFrame(rows)
print(res)

# [S5] Path-level reading: a path is supported only if every edge on it agrees in the context
#      where it applies; untestable edges leave the path open.
for s, d, p in paths:
    v = [res.filter(pl.col("edge") == e["id"])["verdict"].to_list() for e in p]
    status = ("untestable" if any(any(x.startswith("untestable") for x in vs) for vs in v)
              else "supported" if all(any(x.startswith("agrees") for x in vs) for vs in v) else "not supported")
    print(f"{s} -> {d} via {[e['id'] for e in p]}: {status}")
print("\nKG elements this answer relied on:")
print(kg.report())
