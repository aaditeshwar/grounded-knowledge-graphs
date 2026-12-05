```python
"""
Godavari basin: which micro-watersheds (MWS) are most water-stressed, and how does stress vary by season?

Stress definition (per MWS)
 Annual / structural stress:
   - groundwater storage trend: OLS slope of welldepth (mm/yr), negative = depletion
   - mean net groundwater change delta_g (mm/yr) and share of deficit years
   - stage of groundwater extraction (soge_dev, %) if available
 Seasonal stress (kharif = Jun-Oct, rabi = Nov-Feb, zaid = Mar-May):
   - climatic water deficit = ET - precipitation in the season (mm), from sub-annual hydrology
   - soil moisture in the season (lower = drier)
   - surface water left in the season: swb rabi_area / kharif_area and zaid_area / kharif_area

Each indicator becomes a percentile rank within the basin (1 = most stressed); a season's stress index is
the mean of its seasonal indicators plus the annual groundwater indicators (so the index is comparable
across seasons). The script lists the most stressed MWS overall and per season, and how stress shifts across seasons.

Assumptions
- precipitation, et in mm; soil_moisture in the CoRE Stack unit (relative comparisons only); areas in ha.
- welldepth = cumulative delta_g (mm). Year = agricultural-year label castable to its start year.
- Season months are assigned here from sub_annual_date, so the result does not depend on how
  CoRE Lens labels seasons.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

SEASON_OF_MONTH = {6: "kharif", 7: "kharif", 8: "kharif", 9: "kharif", 10: "kharif",
                   11: "rabi", 12: "rabi", 1: "rabi", 2: "rabi",
                   3: "zaid", 4: "zaid", 5: "zaid"}
SEASONS = ["kharif", "rabi", "zaid"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def prank(col, higher_is_worse):
    r = pl.col(col).rank("average") / pl.col(col).count()
    return (r if higher_is_worse else 1 - r + 1 / pl.col(col).count()).alias(f"r_{col}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    require(s_r.columns, ["mws_id", "area_ha"], "static")
    require(a_r.columns, ["mws_id", "year", "delta_g", "welldepth"], "annual")
    require(sub_r.columns, ["mws_id", "sub_annual_date", "precipitation", "et"], "sub_annual")
    has_sm = "soil_moisture" in sub_r.columns
    has_swb = all(c in a_r.columns for c in ["kharif_area", "rabi_area", "zaid_area"])
    if not has_sm:
        print("note: soil_moisture not found; seasonal index uses water deficit only")
    if not has_swb:
        print("note: swb seasonal areas not found; surface-water retention skipped")

    s_opt = [c for c in ["state", "district", "tehsil", "aquifer_class", "soge_dev", "class_name"] if c in s_r.columns]
    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    y0, y1 = int(annual["year"].min()), int(annual["year"].max())
    print(f"{args.basin}: {static.height:,} MWS, annual years {y0}-{y1}")

    # --- Annual groundwater indicators ---------------------------------------------------------
    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))
    ann = annual.group_by("mws_id").agg(
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("deficit_share"),
        *([(pl.col("rabi_area").sum() / pl.col("kharif_area").sum()).alias("rabi_sw_retention"),
           (pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_sw_retention")] if has_swb else []),
    ).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")

    # --- Seasonal indicators from sub-annual data -----------------------------------------------
    sub_cols = ["precipitation", "et"] + (["soil_moisture"] if has_sm else [])
    sub = sub_r.df().select("mws_id", "sub_annual_date", *sub_cols)
    if sub.schema["sub_annual_date"] in (pl.Utf8, pl.String):
        sub = sub.with_columns(pl.col("sub_annual_date").str.to_date(strict=False))
    sub = sub.with_columns(
        pl.col("sub_annual_date").dt.month().replace_strict(SEASON_OF_MONTH, return_dtype=pl.Utf8).alias("season"),
        # season-year: Jan-May belong to the agricultural year that started the previous June
        pl.when(pl.col("sub_annual_date").dt.month() >= 6).then(pl.col("sub_annual_date").dt.year())
        .otherwise(pl.col("sub_annual_date").dt.year() - 1).alias("ag_year"),
    )
    # sum P and ET within each season and year, then average over years
    sy = sub.group_by("mws_id", "ag_year", "season").agg(
        pl.col("precipitation").sum().alias("P_mm"), pl.col("et").sum().alias("ET_mm"),
        *([pl.col("soil_moisture").mean().alias("SM")] if has_sm else []))
    seas = sy.group_by("mws_id", "season").agg(
        pl.col("P_mm").mean(), pl.col("ET_mm").mean(),
        (pl.col("ET_mm") - pl.col("P_mm")).mean().alias("deficit_mm"),
        *([pl.col("SM").mean()] if has_sm else []),
        pl.len().alias("n_years"))
    print("\nBasin-wide seasonal water balance (median across MWS, mm per season):")
    print(seas.group_by("season").agg(pl.col("P_mm").median(), pl.col("ET_mm").median(),
                                      pl.col("deficit_mm").median(),
                                      *([pl.col("SM").median()] if has_sm else []),
                                      (pl.col("deficit_mm") > 0).mean().alias("share_mws_in_deficit"))
          .sort(pl.col("season").replace_strict({s: i for i, s in enumerate(SEASONS)})))

    # --- Stress index per season -----------------------------------------------------------------
    annual_crit = [("gw_trend_mm_yr", False), ("dG_mean_mm", False), ("deficit_share", True)]
    if "soge_dev" in ann.columns:
        annual_crit.append(("soge_dev", True))
    ann = ann.with_columns([prank(c, hi) for c, hi in annual_crit])
    ann = ann.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in annual_crit]).alias("gw_stress"))

    per_season = []
    for s in SEASONS:
        d = seas.filter(pl.col("season") == s).join(ann, on="mws_id", how="inner")
        crit = [("deficit_mm", True)] + ([("SM", False)] if has_sm else [])
        if has_swb and s in ("rabi", "zaid"):
            crit.append((f"{s}_sw_retention", False))
        d = d.with_columns([prank(c, hi) for c, hi in crit])
        d = d.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in crit]).alias("seasonal_stress"))
        d = d.with_columns((0.5 * pl.col("seasonal_stress") + 0.5 * pl.col("gw_stress")).alias("stress_index"))
        per_season.append(d.select("mws_id", "season", "deficit_mm", *(["SM"] if has_sm else []),
                                   *([f"{s}_sw_retention"] if has_swb and s != "kharif" else []),
                                   "seasonal_stress", "gw_stress", "stress_index"))
        print(f"\n=== Most stressed MWS in {s.upper()} (index 0-1, 1 = most stressed; criteria: "
              f"{[c for c, _ in crit]} + groundwater) ===")
        print(d.sort("stress_index", descending=True).head(args.top).select(
            "mws_id", *[c for c in ("district", "tehsil") if c in d.columns], "stress_index", "seasonal_stress",
            "gw_stress", "P_mm", "ET_mm", "deficit_mm", *(["SM"] if has_sm else []),
            *([f"{s}_sw_retention"] if has_swb and s != "kharif" else []), "gw_trend_mm_yr", "dG_mean_mm"))

    long = pl.concat(per_season, how="diagonal_relaxed")
    wide = long.pivot(on="season", index="mws_id", values="stress_index").join(
        ann.select("mws_id", *[c for c in ("district", "tehsil", "aquifer_class") if c in ann.columns],
                   "gw_trend_mm_yr", "dG_mean_mm", "gw_stress"), on="mws_id", how="left")
    present = [s for s in SEASONS if s in wide.columns]
    wide = wide.with_columns(
        pl.mean_horizontal(present).alias("mean_stress"),
        pl.max_horizontal(present).alias("max_stress"),
        pl.concat_list(present).list.arg_max().replace_strict({i: s for i, s in enumerate(present)},
                                                              return_dtype=pl.Utf8).alias("worst_season"),
    ).sort("mean_stress", descending=True)

    print(f"\n=== Most water-stressed MWS overall (mean of seasonal indices) — top {args.top} ===")
    print(wide.head(args.top))

    print("\n=== How stress varies by season ===")
    print("Worst season for each MWS (count of MWS):")
    print(wide.group_by("worst_season").len().sort("len", descending=True))
    top_sets = {s: set(long.filter(pl.col("season") == s).sort("stress_index", descending=True)
                       .head(max(args.top, int(0.1 * wide.height)))["mws_id"].to_list()) for s in present}
    print("Overlap of the top-10% stressed MWS between seasons:")
    for i, a in enumerate(present):
        for b in present[i + 1:]:
            print(f"  {a} & {b}: {len(top_sets[a] & top_sets[b])} of {len(top_sets[a])}")
    if "district" in wide.columns:
        print("\nBy district (median stress index per season; share of district MWS in basin top decile overall):")
        cut = wide["mean_stress"].quantile(0.9)
        print(wide.group_by("district").agg(pl.len().alias("n_mws"), *[pl.col(s).median() for s in present],
                                            (pl.col("mean_stress") >= cut).mean().alias("share_top_decile"))
              .sort("share_top_decile", descending=True).head(25))


if __name__ == "__main__":
    main()
```

The first table shows the basin's seasonal water balance: zaid (Mar-May) and rabi normally show ET greater than rainfall, i.e. crops and vegetation draw on stored soil water, groundwater or surface water.
Each per-season table ranks MWS by a 0-1 stress index (1 = most stressed): half seasonal stress (deficit, soil moisture, surface water left) and half groundwater stress (welldepth trend, delta_g, extraction stage), with the raw mm values so you can check them.
The overall table lists MWS that are stressed in every season (high mean_stress) and names each MWS's worst season.
The overlap and district tables show whether the same places are stressed all year or whether stress moves between seasons.
Indices are relative within the Godavari basin, not absolute thresholds: rank 1 means worst in this basin.
