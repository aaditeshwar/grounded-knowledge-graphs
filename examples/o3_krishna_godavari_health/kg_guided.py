"""O3 (KG-guided). Compare the hydrological health of the Krishna and Godavari basins over the last
decade. Which basin is under more stress and why?

"Hydrological health" is read as the share of micro-watersheds in which each water condition in
the KG holds, and its intensity, for two halves of the decade. "Why" is answered from the KG:
for the conditions that differ most, the code compares the signals behind them and the contexts
the KG says they depend on (aquifer, canal, rainfall), so the difference is traced to mechanisms.
Run:  python kg_guided.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.base.namespaces.stats import TestMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] Hydrological health as KG conditions on water. kg.suggest() maps "hydrological health" to the
#      multi-sector vulnerability condition through its alias, which is broader than water; the
#      water conditions are therefore written out explicitly below, so that the trace can be checked.
kg.suggest("hydrological health of the Krishna and Godavari basins", k=4)
WATER = ["groundwater.over_extraction", "groundwater.water_balance_deficit", "irrigation.rabi_water_shortfall",
         "waterbody_shrinkage", "drought.kharif_drought", "drinking_water.scarcity"]
for r in WATER:
    kg.rule(r, why="part of 'hydrological health'")
inds, dims = kg.inputs_for(*WATER)
inds += kg.context_inputs(("aquifer", "canal", "rainfall", "terrain", "cropping"))

# [S2] The same rules for each basin and each half of the decade.
WINDOWS = {"2014-18": ("2014-01-01", "2018-12-31"), "2019-23": ("2019-01-01", "2023-12-31")}
frames, results = [], {}
for basin in ("Krishna", "Godavari"):
    aoi = AoI(args.data, **kg.scope_kwargs(basin=basin))
    results[basin] = aoi.mws.between("2014-01-01", "2023-12-31").annual
    static = aoi.mws.static.df()
    for w, (a, b) in WINDOWS.items():
        annual = aoi.mws.between(a, b).annual.df()
        t = kg.add_contexts(kg.indicator_table(annual, static, inds, why=f"{basin} {w}"), dims=("aquifer", "canal", "rainfall", "terrain", "cropping"))
        for r in WATER:
            t = kg.evaluate_rule(t, r)
        frames.append(t.with_columns(pl.lit(basin).alias("basin"), pl.lit(w).alias("period")))
allt = pl.concat(frames, how="diagonal_relaxed")
kg.caveats("o031", "o018")

# [S3] Health table: share holding and mean intensity where it holds.
health = allt.group_by("basin", "period").agg(
    *[pl.col(f"{r}__holds").fill_null(False).mean().alias(r) for r in WATER]).sort("basin", "period")
print(health)
late = health.filter(pl.col("period") == "2019-23")
diff = {r: late.filter(pl.col("basin") == "Krishna")[r].item() - late.filter(pl.col("basin") == "Godavari")[r].item() for r in WATER}
stressed = "Krishna" if sum(diff.values()) > 0 else "Godavari"
print(f"\nMore micro-watersheds under stress, summed over conditions, in 2019-23: {stressed}")

# [S4] Why: for the two conditions that differ most, compare how often each signal fires in the
#      two basins and give the KG mechanism behind it; then compare the contexts the KG edges depend on.
for r in sorted(WATER, key=lambda r: -abs(diff[r]))[:2]:
    rr = kg.rules[r]
    print(f"\n{rr['label']} ({rr['grounding']}): Krishna minus Godavari = {diff[r]:+.0%}")
    sigs = [s for v in rr["signals"].values() for s in v if s in allt.columns]
    rates = allt.filter(pl.col("period") == "2019-23").group_by("basin").agg([(pl.col(s) >= 0.5).mean().alias(s) for s in sigs])
    for s in sigs:
        k = rates.filter(pl.col("basin") == "Krishna")[s].item() or 0
        g = rates.filter(pl.col("basin") == "Godavari")[s].item() or 0
        if abs(k - g) >= 0.1:
            why = kg.explain(r, [s])
            print(f"  {s}: fires in {k:.0%} (Krishna) vs {g:.0%} (Godavari). {why[0] if why else ''}")
ctx = allt.filter(pl.col("period") == "2019-23").group_by("basin").agg(
    (pl.col("ctx_aquifer") == "hard_rock").mean().alias("hard_rock"), (pl.col("ctx_canal") == "no_canal").mean().alias("no_canal"),
    (pl.col("ctx_rainfall") == "semi_arid").mean().alias("semi_arid"))
print("\nContexts the KG's edges depend on (e003, e006, e009, e010, e089):\n", ctx)
for e in ("e003", "e006", "e009", "e089"):
    kg.edge(e, why="its context differs between basins")

# [S5] Over the decade: change in each condition's share, per basin, and CoRE Lens's tests of
#      the measures behind the main conditions. Storage change (o031) is tested between the two
#      periods in each basin; storage balance per unit rainfall (o033) between basins in each period.
print("\nChange from 2014-18 to 2019-23:")
for basin in ("Krishna", "Godavari"):
    h = health.filter(pl.col("basin") == basin)
    print(basin, {r: round(h[r][1] - h[r][0], 3) for r in WATER})
kg.edge("o033", why="storage balance per unit rainfall compared between basins")
for basin, res in results.items():
    tst = res.stats.test(kg.column("dg_mean", res), periods=[(2014, 2018), (2019, 2023)])
    print(f"{basin}: storage change 2014-18 vs 2019-23:", {k: tst.metadata.get(k) for k in ("method", "p_value", "significant")})
for w in WINDOWS:
    tst = kg.as_result(allt.filter(pl.col("period") == w), results["Krishna"]).stats.test("dg_share", groups="basin")
    print(f"{w}: Krishna vs Godavari storage balance per unit rainfall:", {k: tst.metadata.get(k) for k in ("method", "p_value", "significant")})
print("\nKG elements this answer relied on:")
print(kg.report())
