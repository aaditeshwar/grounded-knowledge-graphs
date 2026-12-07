"""E5 (KG-guided). Recovered micro-watersheds elsewhere that are similar to the Luni basin's."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd
from kglens import KG

kg = KG()
QUERY = ("Which micro-watersheds in other basins that have recovered from groundwater depletion are most "
         "similar to the Luni basin micro-watersheds in terms of rainfall, aquifer and terrain?")
luni = cd.table("Luni")                       # a stand-in district when the Luni basin is not cached
table = cd.table()                             # every cached place; candidates are those outside the Luni data
luni_districts = set(luni["district"].unique().to_list())

kg.suggest(QUERY, k=4)
STOCK = "groundwater_storage"
up = kg.upstream(STOCK, hops=2)
up.cite("what similarity must hold fixed")
switch_dims = up.context_dims()
print("contexts that switch an edge on or off:", switch_dims)
kg.edge("e089", why="aquifer also changes how steeply levels respond to storage loss")
DRIVERS = {"rainfall": "rain_norm", "evapotranspiration": "et_p_ratio", "cropping_intensity": "ci_mean"}
for c in DRIVERS:
    kg.observed_by(c)
kg.edge("o031")
kg.edge("o032", why="late mean storage change marks recovery")
kg.caveats("o031")

targets = luni
cands = table.filter(~pl.col("district").is_in(list(luni_districts)) & (pl.col("dg_late_mean") > 0))
print(f"{targets.height} target micro-watersheds; {cands.height} recovered candidates elsewhere")
keys = [f"ctx_{d}" for d in switch_dims] + ["ctx_terrain"]
drv = list(DRIVERS.values())
cd.need(table, *keys, *drv, "dg_late_mean")

hits = []
for tgt in targets.head(20).iter_rows(named=True):
    sub = cands
    for k in keys:
        sub = sub.filter(pl.col(k) == tgt[k])
    if sub.height == 0:
        continue
    dist = sum((sub[c] - tgt[c]).abs() / (sub[c].std() or 1) for c in drv)
    sub = sub.with_columns(dist.alias("distance"))
    best = sub.sort("distance").head(3)
    for row in best.iter_rows(named=True):
        hits.append({"target": tgt["mws_id"], "match": row["mws_id"], "distance": row["distance"], **{k: row[k] for k in keys}})
print(pl.DataFrame(hits).head(30) if hits else "no matches in the same context classes")
print("\nKG elements this answer relied on:")
print(kg.report())
