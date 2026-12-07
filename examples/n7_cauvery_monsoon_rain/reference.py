"""N7 (data only). Monsoon (kharif) precipitation over the last five years, in the Cauvery basin."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

# [S1] the season table: kharif is the monsoon season (June-October) in CoRE Stack's seasonal water balance
s = cd.table("Cauvery", grain="season")
cd.need(s, "season", "year", "hseas.precipitation", "area_ha")
print("Seasons:", sorted(s["season"].unique().to_list()), "| years:", s["year"].min(), "-", s["year"].max())
print("Note: 'monsoon months' are read as the kharif season; years are agricultural years (2019 = 2019-20).")

# [S2] the last five years that have data
last = sorted(s["year"].unique().to_list())[-5:]
k = s.filter((pl.col("season") == "kharif") & pl.col("year").is_in(last))

# [S3] the basin average each year, weighted by micro-watershed area, and the five-year mean
per_year = (k.group_by("year").agg(((pl.col("hseas.precipitation") * pl.col("area_ha")).sum() / pl.col("area_ha").sum()).alias("kharif_precip_mm"),
                                   pl.col("hseas.precipitation").min().alias("min_mws_mm"), pl.col("hseas.precipitation").max().alias("max_mws_mm"),
                                   pl.len().alias("micro_watersheds"))
            .sort("year"))
print(f"\nKharif precipitation (mm), area-weighted over micro-watersheds, {last[0]}-{last[-1]}:")
print(per_year)
print(f"Five-year mean: {per_year['kharif_precip_mm'].mean():.0f} mm per kharif season")
share = (s.filter(pl.col("year").is_in(last)).group_by("season").agg(pl.col("hseas.precipitation").mean().alias("mm")))
print("\nShare of the year's rain by season (same years):")
print(share.with_columns((pl.col("mm") / pl.col("mm").sum()).round(3).alias("share")).sort("season"))
print("Note: check the season boundaries before reading 'monsoon' as kharif alone: where zaid holds a large share of the "
      "rain, it likely includes the monsoon's onset in June.")
