"""P5 (baseline, no KG). Which microwatersheds in the Godavari basin are most water-stressed, and how
does this vary by season? A comparison point, not a reference answer.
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
sub = aoi.mws.sub_annual   # monthly series, tagged with kharif / rabi / zaid by CoRE Lens' default seasons
df = sub.df()
p, et = find(df, "precip"), find(df, "et")
stress = (sub.derive("deficit", pl.col(et) - pl.col(p))
             .aggregate(pl.col("deficit").mean().alias("mean_deficit"), by="season").df())
print("Mean (ET - P) by season, all micro-watersheds:\n", stress)

per = df.with_columns((pl.col(et) - pl.col(p)).alias("deficit")).group_by("mws_id").agg(pl.col("deficit").mean())
print("Most water-stressed micro-watersheds (largest mean ET - P):\n", per.sort("deficit", descending=True).head(20))
