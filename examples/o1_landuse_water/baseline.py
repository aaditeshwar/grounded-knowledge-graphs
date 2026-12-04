"""O1 (baseline, no KG). Land use change and water availability in peninsular India: an exploratory
analysis. A comparison point, not a reference answer.
Run:  python baseline.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.base.namespaces.stats import ChangeMethod
from core_lens.entities import MWSEntity

from baseline_helpers import find

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
args = ap.parse_args()
AoI.register(MWSEntity)

aoi = AoI(args.data, state=["Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh", "Tamil Nadu", "Kerala", "Goa"])
annual = aoi.mws.annual
df = annual.df()
land = [find(df, "tree_forest"), find(df, "built_up"), find(df, "cropping_intensity")]
water = [find(df, "delta_g"), find(df, "total_area")]   # groundwater change, surface water bodies

# Trend of every land-use and water column per micro-watershed, then correlate the trends.
trends = None
for c in land + water:
    t = annual.stats.change(column=c, from_period=2017, to_period=2023, method=ChangeMethod.TREND).df()
    t = t.select("mws_id", pl.col("slope").alias(f"trend_{c}"))
    trends = t if trends is None else trends.join(t, on="mws_id")
cols = [c for c in trends.columns if c.startswith("trend_")]
print(trends.select(cols).corr())
print("\nConclusion: read the land-use rows of the correlation matrix against the water columns.")
