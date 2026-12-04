"""O2 (baseline, no KG). Briefing for the district water officer of Barmer on groundwater, seasonal
water stress and priority areas. A comparison point, not a reference answer.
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

aoi = AoI(args.data, district="Barmer")
annual = aoi.mws.annual
df = annual.df()
gw, p, swb = find(df, "delta_g"), find(df, "precip"), find(df, "rabi_area")

trend = annual.stats.change(column=gw, from_period=2012, to_period=2023, method=ChangeMethod.TREND).df()
print("# Barmer water briefing\n")
print(f"Groundwater: {trend.filter(pl.col('slope') < 0).height} of {trend.height} micro-watersheds show a declining trend.")
print(f"Rainfall: district mean {df[p].mean():.0f} mm per year.")
print(f"Surface water in rabi: mean {df[swb].mean():.1f} ha per micro-watershed.")
print("\nPriority areas (steepest groundwater decline):")
print(trend.sort("slope").head(15))
