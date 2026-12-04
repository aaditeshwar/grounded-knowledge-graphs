"""O3 (baseline, no KG). Compare the hydrological health of the Krishna and Godavari basins over the
last decade. A comparison point, not a reference answer.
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

rows = []
for basin in ("Krishna", "Godavari"):
    df = AoI(args.data, basin_name=basin).mws.between("2014-01-01", "2023-12-31").annual.df()
    p, et, gw, swb = find(df, "precip"), find(df, "et"), find(df, "delta_g"), find(df, "total_area")
    for half, (a, b) in {"2014-18": (2014, 2018), "2019-23": (2019, 2023)}.items():
        d = df.filter(pl.col("year").is_between(a, b))
        rows.append({"basin": basin, "period": half, "rain": d[p].mean(), "et": d[et].mean(),
                     "gw_change": d[gw].mean(), "surface_water": d[swb].mean()})
print(pl.DataFrame(rows))
print("\nConclusion: the basin with lower rainfall, higher ET and more negative groundwater change is under more stress.")
