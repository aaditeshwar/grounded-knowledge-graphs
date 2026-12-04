"""E5 (baseline, no KG). Find microwatersheds in other basins with terrain and hydrology similar to
the Luni basin that have shown groundwater recovery. A comparison point, not a reference answer.
Run:  python baseline.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.base.namespaces.stats import ChangeMethod, SimilarityMethod
from core_lens.entities import MWSEntity

from baseline_helpers import find

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
args = ap.parse_args()
AoI.register(MWSEntity)

aoi = AoI(args.data, state=["Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh"])
annual = aoi.mws.annual
df = annual.df()
p, et, gw = find(df, "precip"), find(df, "et"), find(df, "delta_g")
static = aoi.mws.static.df()

# Recovery: positive trend in groundwater change over the period.
trend = annual.stats.change(column=gw, from_period=2012, to_period=2023, method=ChangeMethod.TREND).df()
recovered = trend.filter(pl.col("slope") > 0).select("mws_id")

# Similarity to a representative Luni micro-watershed on rainfall and ET.
luni = static.filter(pl.col("basin_name") == "Luni")["mws_id"].to_list()
target = luni[0]
sim = annual.stats.similarity(target=target, columns={p: None, et: None}, method=SimilarityMethod.EUCLIDEAN, top_n=200).df()
out = sim.join(recovered, on="mws_id").join(static.select("mws_id", "basin_name"), on="mws_id").filter(pl.col("basin_name") != "Luni")
print(out.head(20))
