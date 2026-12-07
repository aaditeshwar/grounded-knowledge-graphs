"""E1 (data only). 'Seasonal decomposition' of groundwater depletion in Nashik: yearly data has no seasonal cycle,
so the decomposition is done on the seasonal water balance (three seasons a year), then long-term anomalies are found."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np
import polars as pl
import coredata as cd

# [S1] why not the yearly series: one value per year has no within-year cycle to remove (STL needs a period)
y = cd.table("Nashik", grain="year")
cd.need(y, "year", "hydro.delta_g")
print(f"Yearly series: {y['year'].n_unique()} values per micro-watershed; no seasonal period, so STL does not apply.")

# [S2] the seasonal series: storage change per season (kharif, rabi, zaid), years x 3 points per micro-watershed
s = cd.table("Nashik", grain="season")
cd.need(s, "season", "year", "hseas.delta_g", "tehsil")
order = {"kharif": 0, "rabi": 1, "zaid": 2}
s = s.with_columns((pl.col("year") * 3 + pl.col("season").replace_strict(order, return_dtype=pl.Int64)).alias("t")).sort("mws_id", "t")
print(f"Seasonal series: {s.group_by('mws_id').len()['len'].median():.0f} points per micro-watershed (period 3)")

# [S3] classical decomposition: seasonal component = each season's mean for the micro-watershed; the trend is the
# slope of the deseasonalised series (mm per year)
s = s.with_columns((pl.col("hseas.delta_g") - pl.col("hseas.delta_g").mean().over("mws_id", "season")).alias("deseason"))


def slope(t: np.ndarray, v: np.ndarray) -> float:
    ok = ~np.isnan(v)
    return float(np.polyfit(t[ok] / 3.0, v[ok], 1)[0]) if ok.sum() >= 6 else float("nan")


tr = (s.group_by("mws_id", "tehsil", maintain_order=True)
      .agg(pl.col("t"), pl.col("deseason"), pl.col("hseas.delta_g").std().alias("noise_mm"))
      .with_columns(pl.struct("t", "deseason").map_elements(lambda r: slope(np.array(r["t"], float), np.array(r["deseason"], float)),
                                                             return_dtype=pl.Float64).alias("trend_mm_per_yr"))
      .drop("t", "deseason"))
print("\nTrend of seasonal storage change (mm per season, per year):")
print(tr.select(pl.col("trend_mm_per_yr").median().alias("median"), pl.col("trend_mm_per_yr").quantile(0.1).alias("p10"),
                pl.col("trend_mm_per_yr").quantile(0.9).alias("p90")))

# [S4] long-term anomalies: trends far from the district's (robust z-score beyond 2.5)
med = tr["trend_mm_per_yr"].median()
mad = (tr["trend_mm_per_yr"] - med).abs().median() * 1.4826
tr = tr.with_columns(((pl.col("trend_mm_per_yr") - med) / mad).alias("z"))
tr = tr.filter(pl.col("trend_mm_per_yr").is_not_nan())
an = tr.filter(pl.col("z").abs() > 2.5).sort("z")
print(f"\n{an.height} micro-watersheds with anomalous trends (|robust z| > 2.5), by tehsil:")
print(an.group_by("tehsil").agg(pl.len().alias("n"), (pl.col("z") < 0).sum().alias("faster_decline")).sort("n", descending=True))
print(an.head(10))
