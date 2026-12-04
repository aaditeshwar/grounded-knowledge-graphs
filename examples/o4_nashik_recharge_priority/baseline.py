"""O4 and E4 (baseline, no KG). Which 50 microwatersheds in Nashik should get groundwater recharge
interventions, and which 10 are most urgent? A comparison point, not a reference answer.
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

aoi = AoI(args.data, district="Nashik")
annual = aoi.mws.annual.df()
static = aoi.mws.static.df()
gw, rain, ci = find(annual, "delta_g"), find(annual, "precip"), find(annual, "cropping_intensity")
soge = find(static, "soge_dev")

per = annual.group_by("mws_id").agg(pl.col(gw).mean().alias("gw"), pl.col(rain).mean().alias("rain"), pl.col(ci).mean().alias("ci"))
per = per.join(static.select("mws_id", pl.col(soge).alias("soge")), on="mws_id")

# A composite score: z-scores of groundwater decline, extraction stage, cropping intensity and low rainfall.
z = lambda c: (pl.col(c) - pl.col(c).mean()) / pl.col(c).std()
per = per.with_columns((-z("gw") + z("soge") + z("ci") - z("rain")).alias("score")).sort("score", descending=True)
print(per.head(50))
print("\nTop 10 justification: highest combined score of groundwater decline, stage of extraction, "
      "cropping intensity and low rainfall, weighted equally.")
