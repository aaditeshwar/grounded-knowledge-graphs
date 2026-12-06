"""E5 (KG-guided). Similar recovered MWS, using .data() snapshots."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import mws_table
from kglens import KG

kg = KG()
QUERY = ("Which micro-watersheds in other basins that have recovered from groundwater depletion are most "
         "similar to the Luni basin micro-watersheds in terms of rainfall, aquifer and terrain?")
all_t = mws_table()
print("Data: Godda as Luni stand-in; Pune as other-basin candidates.")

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

table = all_t.with_columns(
    pl.when(pl.col("district") == "Godda").then(pl.lit("Luni")).otherwise(pl.lit("Krishna")).alias("basin")
)
targets = table.filter(pl.col("basin") == "Luni")
late = "dg_late_mean" if "dg_late_mean" in table.columns else "dg_share"
cands = table.filter((pl.col("basin") != "Luni") & (pl.col(late) > 0))
print(f"{targets.height} target micro-watersheds; {cands.height} recovered candidates elsewhere")
keys = [f"ctx_{d}" for d in switch_dims] + ["ctx_terrain"]
keys = [k for k in keys if k in table.columns]
drv = [v for v in DRIVERS.values() if v in table.columns]

hits = []
for tgt in targets.head(20).iter_rows(named=True):
    sub = cands
    for k in keys:
        sub = sub.filter(pl.col(k) == tgt[k])
    if sub.height == 0 or not drv:
        continue
    dist = sum((sub[c] - tgt[c]).abs() / (sub[c].std() or 1) for c in drv)
    sub = sub.with_columns(dist.alias("distance"))
    best = sub.sort("distance").head(3)
    for row in best.iter_rows(named=True):
        hits.append({"target": tgt["mws_id"], "match": row["mws_id"], "distance": row["distance"], **{k: row[k] for k in keys}})
print(pl.DataFrame(hits).head(30) if hits else "no matches in the same context classes")
print("\nKG elements this answer relied on:")
print(kg.report())
