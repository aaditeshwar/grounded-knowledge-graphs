"""E6 (data only). Dry-season surface water in Nashik 'by village': villages are not a unit of the data, so the answer
is given per micro-watershed and tehsil, with the number of villages each micro-watershed touches."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

# [S1] what the data holds: micro-watersheds (with a count of villages), not villages
t = cd.table("Nashik")
cd.need(t, "tehsil", "area_ha", "n_villages")
print("Villages are not rows of the data: each micro-watershed carries n_villages, the villages it overlaps. "
      "The answer is per micro-watershed and tehsil.")

# [S2] dry season = zaid (summer); surface water = water-body area in that season, per 100 ha, mean over years
s = cd.table("Nashik", grain="season")
cd.need(s, "season", "year", "swb.area", "area_ha", "tehsil")
z = (s.filter(pl.col("season") == "zaid").group_by("mws_id", "tehsil", "area_ha")
     .agg(pl.col("swb.area").mean().alias("zaid_water_ha"), (pl.col("swb.area") > 0).mean().alias("years_with_water")))
z = z.with_columns((pl.col("zaid_water_ha") / pl.col("area_ha") * 100).alias("zaid_water_per_100ha"))
k = (s.filter(pl.col("season") == "kharif").group_by("mws_id").agg(pl.col("swb.area").mean().alias("kharif_water_ha")))
z = z.join(k, on="mws_id", how="left").with_columns(
    pl.when(pl.col("kharif_water_ha") > 0).then(pl.col("zaid_water_ha") / pl.col("kharif_water_ha")).alias("kept_into_summer"))
z = z.join(t.select("mws_id", "n_villages"), on="mws_id", how="left")

# [S3] lowest access: no summer water at all, then the lowest per 100 ha; and per tehsil
none = z.filter(pl.col("zaid_water_ha").fill_null(0) == 0)
print(f"\n{none.height} of {z.height} micro-watersheds have no surface water in summer in any year, touching "
      f"{int(none['n_villages'].fill_null(0).sum())} village overlaps (a village can touch several micro-watersheds).")
print(none.group_by("tehsil").agg(pl.len().alias("mws_without_summer_water"), pl.col("n_villages").sum().alias("village_overlaps"))
      .sort("mws_without_summer_water", descending=True))
print("\nPer tehsil (area-weighted summer water per 100 ha; share of kharif water still there in summer):")
print(z.group_by("tehsil").agg((pl.col("zaid_water_ha").sum() / pl.col("area_ha").sum() * 100).round(3).alias("zaid_water_per_100ha"),
                               pl.col("kept_into_summer").median().round(3).alias("median_kept_into_summer"),
                               pl.len().alias("mws")).sort("zaid_water_per_100ha"))
print("\nLowest among micro-watersheds that have some summer water:")
print(z.filter(pl.col("zaid_water_ha") > 0).sort("zaid_water_per_100ha").head(10)
      .select("mws_id", "tehsil", "n_villages", "zaid_water_per_100ha", "years_with_water", "kept_into_summer"))
print("Note: surface water only (tanks, ponds, rivers mapped from satellite); wells and piped supply are not in this measure.")
