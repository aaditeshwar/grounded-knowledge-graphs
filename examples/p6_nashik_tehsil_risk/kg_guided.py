"""P6 (KG-guided). Groundwater by tehsil in Nashik and which tehsil is most at risk, from the KG's groundwater conditions."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd
from kglens import KG

kg = KG(verbose=False)
QUERY = ("For each tehsil in Nashik district, what is the average groundwater level across its microwatersheds, "
         "and which tehsil is most at risk?")
RULES = ["groundwater.over_extraction", "groundwater.water_balance_deficit", "groundwater.irrigation_expansion"]

# [S1] the KG: CoRE Stack has no absolute water level; storage change and the modelled level change measure it
kg.concept("groundwater_storage", why="'groundwater level' is read as storage and its modelled level change")
print("measured by dg_share (o033), dg_neg_frac; wl_cum is the modelled cumulative water-level change 2017-24 (m), not a depth")
for r in RULES:
    kg.rule(r, why="'at risk' is read as these groundwater stress conditions")

# [S2] per micro-watershed, with the conditions
t = cd.table("Nashik", conditions=True)
cd.need(t, "tehsil", "area_ha", "wl_cum", "dg_share", "dg_neg_frac", *[f"{r}__holds" for r in RULES], *[f"{r}__intensity" for r in RULES])

# [S3] area-weighted averages per tehsil, and the share of area where each condition holds
w = pl.col("area_ha")
agg = [pl.len().alias("mws"), ((pl.col("wl_cum") * w).sum() / w.sum()).round(2).alias("wl_cum_m"),
       ((pl.col("dg_share") * w).sum() / w.sum()).round(3).alias("dg_share"),
       pl.col("dg_neg_frac").mean().round(2).alias("loss_years_share")]
agg += [((pl.col(f"{r}__holds").cast(pl.Float64) * w).sum() / w.sum()).round(2).alias(r.split(".")[1] + "_area") for r in RULES]
per = t.group_by("tehsil").agg(agg)
per = per.with_columns(pl.max_horizontal([pl.col(r.split(".")[1] + "_area") for r in RULES]).alias("worst_condition_area"))
print("\nPer tehsil (area-weighted; wl_cum in m over 2017-24, negative = falling):")
with pl.Config(tbl_cols=-1, tbl_width_chars=200):
    print(per.sort("worst_condition_area", descending=True))

# [S4] the most at-risk tehsil: largest area under a groundwater stress condition, ties broken by the balance
top = per.sort(["worst_condition_area", "dg_share"], descending=[True, False]).row(0, named=True)
print(f"\nMost at risk: {top['tehsil']} ({top['worst_condition_area']:.0%} of its area under a groundwater stress condition; "
      f"balance {top['dg_share']:+.3f} of rainfall)")
