"""E2 (baseline, no KG). Analyse the water balance situation in the drought-prone regions of India.
A comparison point, not a reference answer.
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

# Drought-prone regions, taken as the commonly cited dry states.
DRY_STATES = ["Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Andhra Pradesh", "Telangana"]
aoi = AoI(args.data, state=DRY_STATES)
annual = aoi.mws.annual.df()
p, et, dg = find(annual, "precip"), find(annual, "et"), find(annual, "delta_g")
static = aoi.mws.static.df().select("mws_id", "state")

bal = (annual.group_by("mws_id").agg(pl.col(p).mean().alias("P"), pl.col(et).mean().alias("ET"), pl.col(dg).mean().alias("dG"))
       .with_columns((pl.col("P") - pl.col("ET")).alias("P_minus_ET")).join(static, on="mws_id"))
print(bal.group_by("state").agg(pl.col("P", "ET", "dG", "P_minus_ET").median()).sort("P_minus_ET"))
print("\nConclusion: states with the lowest P - ET have the worst water balance.")
