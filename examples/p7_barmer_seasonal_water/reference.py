"""P7 (data only). Kharif versus rabi surface water by year, and whether the gap has changed."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

# [S1] yearly water-body area by season
y = cd.table("Barmer", grain="year")
cd.need(y, "year", "swb.kharif_area", "swb.rabi_area")
by_year = (y.group_by("year").agg(pl.col("swb.kharif_area").sum().alias("kharif_ha"), pl.col("swb.rabi_area").sum().alias("rabi_ha"))
           .sort("year").with_columns((pl.col("kharif_ha") - pl.col("rabi_ha")).alias("gap_ha"),
                                      (pl.col("rabi_ha") / pl.col("kharif_ha")).alias("rabi_over_kharif")))
print(by_year)

# [S2] trend of the gap: least-squares slope over the years
def slope(df: pl.DataFrame, x: str, v: str) -> float:
    return df.select(pl.cov(x, v) / pl.col(x).var()).item()

print(f"\nYears {by_year['year'].min()}-{by_year['year'].max()} (agricultural years); the cache has no full decade.")
print(f"trend of the kharif-rabi gap: {slope(by_year, 'year', 'gap_ha'):+.1f} ha per year")
print(f"trend of rabi area as a share of kharif area: {slope(by_year, 'year', 'rabi_over_kharif'):+.4f} per year")
first, last = by_year.head(3)["rabi_over_kharif"].mean(), by_year.tail(3)["rabi_over_kharif"].mean()
print(f"rabi/kharif, first three years {first:.3f} vs last three {last:.3f}")
