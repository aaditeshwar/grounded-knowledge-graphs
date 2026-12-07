"""P2 (data only). Groundwater-level change between 2018 and 2023, per micro-watershed and tehsil."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

START, END = 2018, 2023          # agricultural years; the change is the sum of the yearly changes after START up to END
# [S1] yearly water-level change and storage change per micro-watershed
y = cd.table("Nashik", grain="year")
cd.need(y, "year", "hydro.welldepth", "hydro.delta_g", "tehsil", "wl_cum")
print(f"{y['mws_id'].n_unique()} micro-watersheds, years {y['year'].min()}-{y['year'].max()}")
print("Note: hydro.welldepth is CoRE Stack's modelled yearly water-level change (storage change / specific yield), not a measured level.")

# [S2] change between the two years: sum of yearly changes in START+1 .. END
win = y.filter((pl.col("year") > START) & (pl.col("year") <= END))
chg = (win.group_by("mws_id", "tehsil")
       .agg(pl.col("hydro.welldepth").sum().alias("level_change_m"), pl.col("hydro.delta_g").sum().alias("storage_change_mm"),
            pl.len().alias("n_years"))
       .filter(pl.col("n_years") == END - START))
allzero = win.group_by("mws_id").agg((pl.col("hydro.welldepth") == 0).all().alias("z")).filter(pl.col("z"))
print(f"{allzero.height} micro-watersheds have a change of exactly 0 in every year: read as missing, left out.")
chg = chg.join(allzero.select("mws_id"), on="mws_id", how="anti")
chg = chg.with_columns(pl.when(pl.col("level_change_m") > 0).then(pl.lit("improved"))
                       .when(pl.col("level_change_m") < 0).then(pl.lit("declined")).otherwise(pl.lit("no change")).alias("direction"))
print(f"\nChange in water level, end of {START}-{START - 1999} to end of {END}-{END - 1999}:")
print(chg.select(pl.col("level_change_m").median().alias("median_m"),
                 pl.col("level_change_m").quantile(0.1).alias("p10_m"), pl.col("level_change_m").quantile(0.9).alias("p90_m")))

# [S3] which areas improved and which declined. The modelled change is biased negative (SEFT issue CS-67),
# so places are also compared with each other: the top and bottom quarters of the change.
print("Note: the modelled storage change is biased negative; read the ranking, not only the sign.")
q1, q3 = chg["level_change_m"].quantile(0.25), chg["level_change_m"].quantile(0.75)
chg = chg.with_columns(pl.when(pl.col("level_change_m") >= q3).then(pl.lit("best quarter"))
                       .when(pl.col("level_change_m") <= q1).then(pl.lit("worst quarter")).otherwise(pl.lit("middle")).alias("relative"))
print(chg.group_by("tehsil", "relative").agg(pl.len().alias("n")).pivot(on="relative", index="tehsil", values="n").fill_null(0))
print(chg.group_by("direction").agg(pl.len().alias("micro_watersheds")).sort("direction"))
print(chg.group_by("tehsil").agg(pl.len().alias("n"), pl.col("level_change_m").median().alias("median_change_m"),
                                (pl.col("direction") == "declined").mean().alias("share_declined")).sort("median_change_m"))
print("\nLargest declines:")
print(chg.sort("level_change_m").head(10))
print("Largest improvements:")
print(chg.sort("level_change_m", descending=True).head(10))
