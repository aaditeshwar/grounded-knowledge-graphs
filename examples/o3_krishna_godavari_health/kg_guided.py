"""O3 (KG-guided). Krishna vs Godavari health on example-tehsil snapshots."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd
from kglens import KG

kg = KG()
allt = cd.table(["Krishna", "Godavari"])
print("[data] one scored window, not 2014–18 vs 2019–23.")

kg.suggest("hydrological health of the Krishna and Godavari basins", k=4)
WATER = ["groundwater.over_extraction", "groundwater.water_balance_deficit", "irrigation.rabi_water_shortfall",
         "waterbody_shrinkage", "drought.kharif_drought", "drinking_water.scarcity"]
for r in WATER:
    kg.rule(r, why="part of 'hydrological health'")
kg.inputs_for(*WATER)
kg.caveats("o031", "o018")

for r in WATER:
    allt = kg.evaluate_rule(allt, r)
health = allt.group_by("place").agg(*[pl.col(f"{r}__holds").fill_null(False).mean().alias(r) for r in WATER]).sort("place")
print(health)
k = health.filter(pl.col("place") == "Krishna")
g = health.filter(pl.col("place") == "Godavari")
diff = {r: (k[r].item() or 0) - (g[r].item() or 0) for r in WATER}
stressed = "Krishna" if sum(diff.values()) > 0 else "Godavari"
print(f"\nMore micro-watersheds under stress, summed over conditions: {stressed}")
for r in sorted(WATER, key=lambda r: -abs(diff[r]))[:2]:
    rr = kg.rules[r]
    print(f"\n{rr['label']} ({rr['grounding']}): Krishna minus Godavari = {diff[r]:+.0%}")
    sigs = list(dict.fromkeys(s for v in rr["signals"].values() for s in v))
    cd.need(allt, *sigs)
    rates = allt.group_by("place").agg([(pl.col(s) >= 0.5).mean().alias(s) for s in sigs])
    for s in sigs:
        kv = rates.filter(pl.col("place") == "Krishna")[s].item() or 0
        gv_ = rates.filter(pl.col("place") == "Godavari")[s].item() or 0
        if abs(kv - gv_) >= 0.1:
            why = kg.explain(r, [s])
            print(f"  {s}: fires in {kv:.0%} (Krishna) vs {gv_:.0%} (Godavari). {why[0] if why else ''}")
ctx = allt.group_by("place").agg(
    (pl.col("ctx_aquifer") == "hard_rock").mean().alias("hard_rock"),
    (pl.col("ctx_canal") == "no_canal").mean().alias("no_canal"),
    (pl.col("ctx_rainfall") == "semi_arid").mean().alias("semi_arid"))
print(ctx)
print("\nKG elements this answer relied on:")
print(kg.report())
