"""O1 (KG-guided). Land use vs water availability on .data() rows."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import mws_table, pearson
from kglens import KG, _ctx_dims

kg = KG()
QUERY = "Is there a relationship between land use change and water availability across micro-watersheds in peninsular India?"
table = mws_table().filter(pl.col("state") == "Maharashtra")
print("Data: Pune example tehsils (peninsular India stand-in; Karnataka–Kerala not in cache).")

kg.suggest("land use change", k=6)
kg.suggest("water availability", k=4)
LAND = ["deforestation", "tree_cover", "urban_conversion", "cropping_intensity"]
WATER = ["groundwater_storage", "surface_water_storage"]
for c in LAND + WATER:
    kg.concept(c, why="land use" if c in LAND else "water availability")

sg = kg.neighbourhood(LAND, direction="down", hops=4)
paths = [(p[0]["from"], d, p) for d in WATER for p in sg.paths(to=d)]
edges_on_paths = {e["id"]: e for _, _, p in paths for e in p}
for s, d, p in paths:
    print(f"path {s} -> {d}: {', '.join(e['id'] for e in p)}  (sign {({1: '+', -1: '-', 0: 'unclear'})[kg.path_sign(p)]})")
for eid in edges_on_paths:
    kg.edge(eid, why="on a land-use to water path")

concepts = sorted({c for e in edges_on_paths.values() for c in (e["from"], e["to"])})
obs = {c: kg.observed_by(c) for c in concepts}
pick = {c: (o[0]["to"] if o else None) for c, o in obs.items()}
trend = {c: next((x["to"] for x in o if "slope" in x["to"] or "trend" in x["to"]), None) for c, o in obs.items()}
dims = sorted({d for e in edges_on_paths.values() for d in _ctx_dims(" ".join(kg.contexts_of(e)))})

rows = []
for eid, e in edges_on_paths.items():
    x = pick.get(e["from"])
    y = (trend.get(e["to"]) or pick.get(e["to"])) if e["kind"] == "accumulation" else pick.get(e["to"])
    if not x or not y or x not in table.columns or y not in table.columns:
        rows.append({"edge": eid, "context": "-", "n": 0, "r": None, "verdict": "untestable: no column for " + (e["from"] if not x else e["to"])})
        continue
    sign_x = next(o for o in obs[e["from"]] if o["to"] == x)["sign"]
    sign_y = next((o for o in obs[e["to"]] if o["to"] == y), {"sign": "+"})["sign"]
    flip = (1 if sign_x == "+" else -1) * (1 if sign_y == "+" else -1)
    edge_dims = [f"ctx_{d}" for d in _ctx_dims(" ".join(kg.contexts_of(e))) if f"ctx_{d}" in table.columns]
    groups = table.partition_by(edge_dims) if edge_dims else [table]
    for g in groups:
        ctx = "/".join(str(g[d][0]) for d in edge_dims) if edge_dims else "all"
        r = pearson(g, x, y)
        adj = None if r is None else r * flip
        rows.append({"edge": eid, "context": ctx, "n": g.height, "r": adj,
                     "verdict": kg.check_sign(adj, e, label=f"{eid} {ctx}")})
print(pl.DataFrame(rows))
print("\nKG elements this answer relied on:")
print(kg.report())
