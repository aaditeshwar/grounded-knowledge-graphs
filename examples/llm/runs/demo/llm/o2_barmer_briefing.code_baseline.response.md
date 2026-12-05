```python
"""
Briefing for the District Water Officer, Barmer (Rajasthan): groundwater situation, seasonal water stress,
and priority micro-watersheds (MWS) for intervention. Data: CoRE Stack via CoRE Lens.

Sections
 1. Groundwater situation: district-wide annual water balance (P, ET, runoff, delta_g), trend in groundwater
    storage (welldepth slope) per MWS, share of deficit years, stage of groundwater development (soge).
 2. Seasonal water stress: monthly rainfall, ET and soil moisture; surface water bodies that still hold water in
    rabi and zaid as a share of their kharif extent; drought weeks per year.
 3. Priority areas: a transparent composite score per MWS (percentile ranks, equal weights by default),
    with the top MWS and a tehsil summary.

Assumptions
- precipitation, et, runoff, delta_g in mm; welldepth is cumulative delta_g (mm), so a negative slope means
  groundwater storage is falling.
- swb kharif_area / rabi_area / zaid_area are the areas (ha) of surface water seen in each season.
- moderate / severe are numbers of weeks in moderate / severe drought in the year.
- soge class_name is the CGWB stage-of-extraction category (Safe / Semi-critical / Critical / Over-exploited).
- Year column is an agricultural-year label castable to its start year.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod, AnomalyTsMethod


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def optional(result, cols, label):
    miss = [c for c in cols if c not in result.columns]
    if miss:
        print(f"  note [{label}]: not found, skipped: {miss}")
    return [c for c in cols if c in result.columns]


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def pct_rank(col, higher_is_worse=True):
    r = pl.col(col).rank("average") / pl.col(col).count()
    return (r if higher_is_worse else 1 - r).alias(f"r_{col}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Barmer")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(25)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    require(s_r, ["mws_id", "area_ha", "tehsil"], "static")
    require(a_r, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"], "annual")
    s_opt = optional(s_r, ["class_name", "soge_dev", "aquifer_class", "terrain_description"], "static")
    a_opt = optional(a_r, ["moderate", "severe", "dry_spell", "kharif_area", "rabi_area", "zaid_area",
                           "cropping_intensity", "soil_and_water_conservation", "irrigation_on_farms"], "annual")

    static = s_r.df().select("mws_id", "tehsil", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    years = sorted(annual["year"].unique().to_list())
    y0, y1 = years[0], years[-1]
    print(f"BRIEFING: {args.district} district | {static.height:,} micro-watersheds | "
          f"{static['area_ha'].sum():,.0f} ha | data years {y0}-{y1}")

    # ---------------- 1. GROUNDWATER SITUATION ----------------
    print("\n" + "=" * 80 + "\n1. GROUNDWATER SITUATION\n" + "=" * 80)
    aw = annual.join(static.select("mws_id", "area_ha"), on="mws_id")
    wmean = lambda c: ((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").filter(pl.col(c).is_not_null()).sum()).alias(c)
    yearly = aw.group_by("year").agg(wmean("precipitation"), wmean("et"), wmean("runoff"), wmean("delta_g"),
                                     (pl.col("delta_g") < 0).mean().alias("share_mws_deficit")).sort("year")
    print("District water balance per year (area-weighted mm):")
    print(yearly)
    print(f"Mean annual: P={yearly['precipitation'].mean():.0f} mm, ET={yearly['et'].mean():.0f} mm, "
          f"runoff={yearly['runoff'].mean():.0f} mm, net groundwater change={yearly['delta_g'].mean():+.0f} mm")

    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df().select(
        "mws_id", pl.col("slope").alias("gw_trend_mm_yr"))
    per_mws = annual.group_by("mws_id").agg(
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("ET_over_P"),
        *([(pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks")]
          if {"moderate", "severe"} <= set(a_opt) else []),
        *([pl.col("cropping_intensity").mean()] if "cropping_intensity" in a_opt else []),
        *([pl.col(c).sum() for c in ("soil_and_water_conservation", "irrigation_on_farms") if c in a_opt]),
    ).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")

    print(f"\nMWS with falling groundwater storage (welldepth slope < 0): "
          f"{(per_mws['gw_trend_mm_yr'] < 0).sum()} of {per_mws.height} "
          f"({(per_mws['gw_trend_mm_yr'] < 0).mean():.0%})")
    if "class_name" in per_mws.columns:
        print("\nStage of groundwater extraction (CGWB category), MWS count and area:")
        print(per_mws.group_by("class_name").agg(pl.len().alias("n_mws"), pl.col("area_ha").sum(),
                                                 pl.col("gw_trend_mm_yr").median()).sort("n_mws", descending=True))
    if "aquifer_class" in per_mws.columns:
        print("\nBy aquifer class:")
        print(per_mws.group_by("aquifer_class").agg(pl.len().alias("n_mws"), pl.col("dG_mean_mm").median(),
                                                    pl.col("gw_trend_mm_yr").median()))

    # Unusual recent years per MWS vs own baseline
    if len(years) >= 6:
        base = (y0, years[-4])
        tgt = (years[-3], y1)
        an = a_r.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                               baseline=base, target_years=tgt, threshold=2.0).df()
        if "anomaly_score" in an.columns:
            print(f"\nRecent groundwater anomalies {tgt[0]}-{tgt[1]} vs baseline {base[0]}-{base[1]} (MAD score):")
            print(f"  MWS-years with score <= -2 (unusually large deficit): {(an['anomaly_score'] <= -2).sum()}")

    # ---------------- 2. SEASONAL WATER STRESS ----------------
    print("\n" + "=" * 80 + "\n2. SEASONAL WATER STRESS\n" + "=" * 80)
    sub_cols = optional(sub_r, ["precipitation", "et", "soil_moisture"], "sub_annual")
    if sub_cols and "sub_annual_date" in sub_r.columns:
        monthly = sub_r.aggregate(*[pl.col(c).sum() if c != "soil_moisture" else pl.col(c).mean() for c in sub_cols],
                                  by="month").df()
        # aggregate is per MWS and month: average across MWS -> district climatology
        print("District monthly climatology (mean across MWS; P and ET summed within each month, then averaged over years):")
        n_years = max(1, len(years))
        clim = monthly.group_by("month").agg(
            *[(pl.col(c).mean() / (n_years if c != "soil_moisture" else 1)).alias(c) for c in sub_cols]).sort("month")
        if {"precipitation", "et"} <= set(sub_cols):
            clim = clim.with_columns((pl.col("precipitation") - pl.col("et")).alias("P_minus_ET"))
        print(clim)
        print("(Assumption: aggregate(by='month') pools all years; we divide sums by the number of years. "
              "Months with P_minus_ET < 0 are water-deficit months.)")

    if {"kharif_area", "rabi_area", "zaid_area"} <= set(a_opt):
        swb = annual.group_by("year").agg(pl.col("kharif_area").sum(), pl.col("rabi_area").sum(),
                                          pl.col("zaid_area").sum()).sort("year").with_columns(
            (pl.col("rabi_area") / pl.col("kharif_area")).alias("rabi_retention"),
            (pl.col("zaid_area") / pl.col("kharif_area")).alias("zaid_retention"))
        print("\nSurface water bodies, district total area (ha) by season; retention = share of kharif extent left:")
        print(swb)
        ret = annual.group_by("mws_id").agg(
            (pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_retention"))
        per_mws = per_mws.join(ret, on="mws_id", how="left")

    if "drought_weeks" in per_mws.columns:
        dy = annual.group_by("year").agg(
            (pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("mean_drought_weeks"),
            (pl.col("severe").fill_null(0) > 0).mean().alias("share_mws_severe")).sort("year")
        print("\nDrought weeks per year (mean across MWS) and share of MWS with any severe-drought week:")
        print(dy)

    # ---------------- 3. PRIORITY AREAS ----------------
    print("\n" + "=" * 80 + "\n3. PRIORITY MICRO-WATERSHEDS FOR INTERVENTION\n" + "=" * 80)
    crit = [("gw_trend_mm_yr", False), ("dG_mean_mm", False), ("share_deficit_years", True)]
    if "drought_weeks" in per_mws.columns:
        crit.append(("drought_weeks", True))
    if "zaid_retention" in per_mws.columns:
        crit.append(("zaid_retention", False))
    if "soge_dev" in per_mws.columns:
        crit.append(("soge_dev", True))  # higher stage of extraction = worse
    print("Criteria (equal weight; percentile rank where 1 = worst in district):")
    for c, worse_high in crit:
        print(f"  - {c}: {'higher' if worse_high else 'lower'} is worse")
    scored = per_mws.with_columns([pct_rank(c, w) for c, w in crit])
    scored = scored.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in crit]).alias("priority_score")) \
        .sort("priority_score", descending=True).with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    show = ["rank", "mws_id", "tehsil", "priority_score", "area_ha"] + [c for c, _ in crit] + \
        [c for c in ("class_name", "aquifer_class", "soil_and_water_conservation") if c in scored.columns]
    print(f"\nTop {args.top} priority MWS:")
    print(scored.select(show).head(args.top))

    print("\nTehsil summary (priority = share of the district's top-quartile MWS in the tehsil):")
    cut = scored["priority_score"].quantile(0.75)
    print(scored.group_by("tehsil").agg(
        pl.len().alias("n_mws"),
        (pl.col("priority_score") >= cut).sum().alias("n_top_quartile"),
        pl.col("gw_trend_mm_yr").median(), pl.col("dG_mean_mm").median(),
        *([pl.col("zaid_retention").median()] if "zaid_retention" in scored.columns else []),
    ).sort("n_top_quartile", descending=True))

    print("\nSuggested reading: MWS with falling storage AND low dry-season surface water are candidates for "
          "recharge structures and demand management; where soge is Over-exploited, demand-side measures "
          "(crop choice, micro-irrigation) matter more than new structures.")


if __name__ == "__main__":
    main()
```

Section 1 gives the district water balance per year and how many MWS have falling groundwater storage (welldepth slope < 0, mm/yr), broken down by CGWB extraction category.
Section 2 shows when stress happens: deficit months (P_minus_ET < 0), how much surface water is left in rabi and zaid compared with kharif, and drought weeks per year.
Section 3 ranks MWS with a transparent equal-weight score (each criterion is a 0-1 percentile, 1 = worst) and summarises by tehsil; check the top MWS against field knowledge before acting.
Barmer is arid with very low rainfall, so small absolute delta_g values can still be large relative to recharge; read dG together with P_mm.
