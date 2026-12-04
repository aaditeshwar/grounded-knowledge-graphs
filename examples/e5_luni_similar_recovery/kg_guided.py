"""E5 (KG-guided). We are planning a watershed restoration project in the Luni basin. Find
microwatersheds in other basins that have similar terrain and hydrological characteristics but
have shown recovery in groundwater levels, so we can learn from their interventions.

"Similar" is defined by the KG: the contexts that change how groundwater storage responds
(the applies_in and context effects on the edges into storage and recharge) must match exactly,
because they are categorical switches, and only then is distance measured on the continuous
drivers of those edges. "Recovery" is a change in the observed storage trend.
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
ap.add_argument("--target-basin", default="Luni")
ap.add_argument("--states", default="Rajasthan,Gujarat,Maharashtra,Karnataka,Telangana,Andhra Pradesh,Madhya Pradesh,Tamil Nadu")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] Which contexts change how storage responds? Read them off the edges into storage and recharge.
edges = kg.into("groundwater_storage", why="what similarity must hold fixed") + kg.into("groundwater_recharge", why="what similarity must hold fixed")
switch_dims = sorted({c.split(".")[1].split()[0] for e in edges for c in kg.contexts_of(e) if c.startswith("ctx.")})
print("contexts that switch an edge on or off:", switch_dims)            # aquifer, canal
kg.edge("e089", why="aquifer also changes how steeply levels respond to storage loss")

# [S2] The continuous drivers of those edges, through their indicators: rainfall (e002),
#      evapotranspiration relative to rainfall (e009), extraction pressure via cropping (e006).
DRIVERS = {"rainfall": "rain_norm", "evapotranspiration": "et_p_ratio", "cropping_intensity": "ci_mean"}
for c in DRIVERS:
    kg.observed_by(c)
print("[not in KG] terrain -> recharge: terrain class is used as a third match key because the user asked for it, and flagged")

# [S3] Recovery = storage that was falling and is now rising: the early mean change was negative
#      and the last three years' mean change is positive (o031, o032). Modelled delta G leans
#      negative, so a positive late mean is a strong sign of recovery.
kg.edge("o031"); kg.edge("o032", why="late mean storage change marks recovery")
kg.caveats("o031")

aoi = AoI(args.data, **kg.scope_kwargs(state=args.states.split(",")))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
IND = list(DRIVERS.values()) + ["dg_mean", "dg_late_mean", "dg_neg_frac"] + kg.context_inputs(("aquifer", "canal", "rainfall", "terrain"))
table = kg.indicator_table(annual, static, IND)
early = kg.indicator_table(annual.filter(pl.col("year") <= annual["year"].min() + 5), static, ["dg_mean"], why="early-period storage change")
table = kg.add_contexts(table.join(early.rename({"dg_mean": "dg_early"}), on="mws_id"))
basin = static.select("mws_id", pl.col(kg.scope_keys.get("basin", "basin_name")).alias("basin"))
table = table.join(basin, on="mws_id")

# [S4] Targets: the Luni micro-watersheds. Candidates: other basins, recovered.
targets = table.filter(pl.col("basin") == args.target_basin)
cands = table.filter((pl.col("basin") != args.target_basin) & (pl.col("dg_early") < 0) & (pl.col("dg_late_mean") > 0))
print(f"{targets.height} target micro-watersheds; {cands.height} recovered candidates elsewhere")

# [S5] Match exactly on the switching contexts (and terrain), then rank by distance on the
#      standardised drivers.
keys = [f"ctx_{d}" for d in switch_dims] + ["ctx_terrain"]
z = {v: (table[v].mean(), table[v].std()) for v in DRIVERS.values()}
zc = lambda df, s: df.with_columns([((pl.col(v) - z[v][0]) / z[v][1]).alias(f"z_{v}{s}") for v in DRIVERS.values()])
pairs = zc(targets, "_t").join(zc(cands, "_c"), on=keys, suffix="_c")
dist = sum((pl.col(f"z_{v}_t") - pl.col(f"z_{v}_c")) ** 2 for v in DRIVERS.values()) ** 0.5
pairs = pairs.with_columns(dist.alias("distance"))
best = (pairs.sort("distance").group_by("mws_id", maintain_order=True).head(3)
        .select("mws_id", *keys, pl.col("mws_id_c").alias("match"), pl.col("basin_c").alias("match_basin"),
                "distance", pl.col("dg_early_c").alias("match_dg_early"), pl.col("dg_late_mean_c").alias("match_dg_late")))
print(best.head(30))
unmatched = targets.join(pairs.select("mws_id").unique(), on="mws_id", how="anti")
print(f"\n{unmatched.height} Luni micro-watersheds have no recovered match with the same aquifer, canal and terrain context.")

# [S6] What the matches did is not in CoRE Stack's MWS data nor in the KG: interventions are SEFT
#      definitions linked to rules, and works data (e.g. MGNREGA) has no KG concept yet.
print("[KG gap] interventions and their effects are not in the KG; look up works in the matched micro-watersheds next")
print("\nKG elements this answer relied on:")
print(kg.report())
