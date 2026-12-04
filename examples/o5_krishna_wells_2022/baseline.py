"""O5 (baseline, no KG). Wells dried up unusually early in 2022 despite normal rainfall, Krishna basin.

What an agent that knows CoRE Lens and the CoRE Stack columns, but not the knowledge graph,
would plausibly write. It is a comparison point, not a reference answer.
Run:  python baseline.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.base.namespaces.stats import ChangeMethod, CorrelateMethod
from core_lens.entities import MWSEntity

from baseline_helpers import find

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
args = ap.parse_args()
AoI.register(MWSEntity)

aoi = AoI(args.data, basin_name="Krishna")
annual = aoi.mws.between("2015-01-01", "2022-12-31").annual
df = annual.df()
rain, gw, ci = find(df, "precip"), find(df, "delta_g"), find(df, "cropping_intensity")

# Was 2022 rainfall normal? Compare the calendar year 2022 with the 2015-2021 mean.
clim = df.filter(pl.col("year") < 2022).group_by("mws_id").agg(pl.col(rain).mean().alias("rain_clim"))
r22 = df.filter(pl.col("year") == 2022).select("mws_id", pl.col(rain).alias("rain_2022"))
rain_check = r22.join(clim, on="mws_id").with_columns((pl.col("rain_2022") / pl.col("rain_clim") - 1).alias("rain_dev"))
print("Median 2022 rainfall deviation:", rain_check["rain_dev"].median())

# How much did groundwater change from 2021 to 2022?
gw_change = annual.stats.change(column=gw, from_period=2021, to_period=2022, method=ChangeMethod.ABSOLUTE).df()
worst = gw_change.sort("change").head(25)
print("Largest groundwater declines 2021 -> 2022:\n", worst)

# Is the decline related to cropping intensity?
corr = annual.stats.correlate(columns=[gw, ci], method=CorrelateMethod.SPEARMAN, across="entity")
print("Correlation of groundwater change and cropping intensity:", corr.metadata)

print("\nConclusion: rainfall in 2022 was close to normal, so the early drying is likely due to "
      "over-pumping in the micro-watersheds with the largest groundwater declines.")
