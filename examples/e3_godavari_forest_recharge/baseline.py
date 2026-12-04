"""E3 (baseline, no KG). Godavari basin: does more forest cover go with better groundwater recharge,
and has this changed over the past decade? A comparison point, not a reference answer.
Run:  python baseline.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

from baseline_helpers import find

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
args = ap.parse_args()
AoI.register(MWSEntity)

aoi = AoI(args.data, basin_name="Godavari")
df = aoi.mws.between("2013-01-01", "2022-12-31").annual.df()
forest, gw, area = find(df, "tree_forest"), find(df, "delta_g"), None
static = aoi.mws.static.df()
area = find(static, "area")
df = df.join(static.select("mws_id", area), on="mws_id")

for label, (a, b) in {"2013-17": (2013, 2017), "2018-22": (2018, 2022)}.items():
    per = (df.filter(pl.col("year").is_between(a, b)).group_by("mws_id")
           .agg((pl.col(forest) / pl.col(area)).mean().alias("forest_share"), pl.col(gw).mean().alias("gw_change")))
    r = per.select(pl.corr("forest_share", "gw_change")).item()
    print(f"{label}: Pearson r(forest share, groundwater change) = {r:.3f} across {per.height} micro-watersheds")

print("\nConclusion: compare the two correlations; a higher r in the later period means forests now "
      "support recharge more strongly.")
