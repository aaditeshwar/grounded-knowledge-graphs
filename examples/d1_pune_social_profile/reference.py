"""D1 (data only). Scheduled Caste and Tribe shares and literacy across Pune's tehsils."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

# [S1] census columns, apportioned from villages to micro-watersheds
t = cd.table("Pune")
cd.need(t, "tehsil", "pop", "sc_share", "st_share", "literacy", "cov_social")
print("Village census data apportioned to micro-watersheds; cov_social is the share of each micro-watershed covered.")
t = t.filter(pl.col("cov_social") >= 0.5).drop_nulls(["pop", "sc_share", "st_share", "literacy"])

# [S2] population-weighted shares per tehsil
w = lambda c: (pl.col(c) * pl.col("pop")).sum() / pl.col("pop").sum()  # noqa: E731
print(t.group_by("tehsil").agg(pl.len().alias("micro_watersheds"), pl.col("pop").sum().alias("population"),
                               w("sc_share").alias("sc_share"), w("st_share").alias("st_share"), w("literacy").alias("literacy_pct"))
      .sort("tehsil"))

# [S3] is literacy lower where the ST share is higher?
r = cd.corr(t, "st_share", "literacy")
print(f"correlation of ST share and literacy across {t.height} micro-watersheds: {r:+.2f}" if r is not None else "too few rows")
hi = t.filter(pl.col("st_share") >= t["st_share"].quantile(0.75))
print(f"literacy, top quarter by ST share: {hi['literacy'].median():.1f}%; all: {t['literacy'].median():.1f}%")
