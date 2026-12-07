"""E7 (KG-guided). Soil moisture is not a column of the data: the KG says how it is observed indirectly (drought weeks,
o038; worst-year kharif sowing, o039), and the trend of those yearly proxies over the last five years is shown for a
stand-in for the Deccan plateau, a region rather than a place in the data."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np
import polars as pl
import coredata as cd
from kglens import KG
from kgquery import ask

kg = KG(verbose=False)
QUERY = "Show me the trend in soil moisture across microwatersheds in the Deccan plateau over the last 5 years."

# [S1] the KG: soil moisture has no direct indicator; it is observed through drought weeks and kharif sowing
m = ask(kg, {"type": "how_to_measure", "params": {"concept": "soil_moisture"}})
print("Soil moisture is not measured directly in CoRE Stack. The KG observes it through:", [i["id"] if isinstance(i, dict) else i for i in m.indicators])
kg.edge("o038", why="drought weeks rise as soil moisture falls (sign -)")
kg.edge("o039", why="worst-year kharif sowing tracks soil moisture (sign +)")
kg.caveats("o038", "o039")

# [S2] the yearly proxies, for the stand-in place
y = cd.table("Deccan plateau", grain="year")
cd.need(y, "year", "drought.moderate", "drought.severe", "drought.dry_spell", "drought.kharif_cropped_area", "area_ha")
last = sorted(y["year"].unique().to_list())[-5:]
y = y.filter(pl.col("year").is_in(last)).with_columns((pl.col("drought.moderate") + pl.col("drought.severe")).alias("drought_weeks"))

# [S3] the region's yearly values, and per micro-watershed trends (slope over the five years)
print(f"\nYearly proxies, {last[0]}-{last[-1]} (median over micro-watersheds; more drought weeks = drier soil):")
print(y.group_by("year").agg(pl.col("drought_weeks").median().alias("drought_weeks"), pl.col("drought.dry_spell").median().alias("dry_spell_weeks"),
                             (pl.col("drought.kharif_cropped_area") / pl.col("area_ha")).median().round(3).alias("kharif_sown_share")).sort("year"))


def slope(t, v):
    t, v = np.array(t, float), np.array(v, float)
    ok = ~np.isnan(v)
    return float(np.polyfit(t[ok], v[ok], 1)[0]) if ok.sum() >= 4 else None


tr = (y.group_by("mws_id").agg(pl.col("year"), pl.col("drought_weeks"))
      .with_columns(pl.struct("year", "drought_weeks").map_elements(lambda r: slope(r["year"], r["drought_weeks"]), return_dtype=pl.Float64)
                    .alias("drought_weeks_per_yr")))
print("\nPer micro-watershed trend in drought weeks (weeks per year; positive = drying):")
print(tr.select(pl.col("drought_weeks_per_yr").median().alias("median"), (pl.col("drought_weeks_per_yr") > 0).mean().round(2).alias("share_drying")))
print("Note: these are indirect signs of kharif soil moisture (KG caveat on o038/o039), not a soil-moisture measurement.")
