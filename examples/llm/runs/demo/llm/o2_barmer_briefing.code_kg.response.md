```python
#!/usr/bin/env python3
"""
Briefing for the District Water Officer, Barmer (Rajasthan): groundwater situation, seasonal water stress,
and priority micro-watersheds (MWS) for intervention. CoRE Stack data via CoRE Lens.

KG-grounded design
  Groundwater situation
    - groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092):
        s_soge_stage (soge_stage, fires 70 / severe 100), s_gw_deficit (dg_share LOW, pooled 25th/10th pct,
        limited by -0.1/-0.2), s_dg_neg_years (dg_neg_frac HIGH, pooled 75th/90th pct);
        contexts hard rock, high CI (ci_mean 1.5/1.8), headwater, no canal & no river.
    - groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio > 1.0 (no canal) / 1.15 (canal).
    - drinking_water.salinity (ungrounded): block assessed saline; piped_water_coverage LOW (0.5 / 0.2).
    - Storage causes (enumerate_causes): extraction e007 (-), ET e009 (- where no canal), rainfall e002 (+),
      monsoon variability e003 (- hard rock only). Recharge, canal seepage, market pull: NOT measurable.
  Seasonal stress: monthly rainfall / ET / soil moisture (sub-annual hydro) and kharif -> rabi -> zaid survival of
    surface water bodies (swb) - descriptive; the KG notes given here define no seasonal threshold, so none is invented.
  Priority = max of condition intensities (0-100, severe at 70), reported per MWS and summarised per tehsil.

Assumptions: s_gw_deficit thresholds = min(pooled pct, limit) (never looser than the KG limit);
canal / river counts in 'canal_n' / 'river_n' (names uncertain); system gates need irrigation-source shares
that CoRE Stack lacks: skipped. Modelled delta_g may be biased; it is used as given.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def grade(x, fire, severe, direction="high"):
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return pl.when(x.is_null()).then(0.0).when(~hit).then(0.0).otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Barmer")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], "annual")
    require(st, ["mws_id", "area_ha"], "static")
    gaps = ["System gates (sys_gw_users, sys_irrigated, sys_socio) skipped: irrigation-source shares not in CoRE Stack."]

    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        pl.col("delta_g").sort_by("year").tail(3).mean().alias("dg_late_mean"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        ((xc * (pl.col("et") - pl.col("et").mean())).sum() / (xc * xc).sum()).alias("et_slope"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
    ]
    if "cropping_intensity" in an.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))
    else:
        gaps.append("cropping_intensity missing: ctx_high_ci not evaluated.")
    if "welldepth" in an.columns:
        aggs.append(pl.col("welldepth").sort_by("year").last().alias("welldepth_last"))
    swb_ok = all(c in an.columns for c in ["kharif_area", "rabi_area", "zaid_area"])
    if swb_ok:
        aggs += [pl.col("kharif_area").mean().alias("swb_kharif_ha"), pl.col("rabi_area").mean().alias("swb_rabi_ha"),
                 pl.col("zaid_area").mean().alias("swb_zaid_ha")]
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "tehsil", "area_ha", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        canal_col, river_col, "total_hhd", "total_hhd_having_piped_water_connection"] if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")

    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        no_canal=(pl.col(canal_col) == 0) if canal_col else pl.lit(None, dtype=pl.Boolean),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(None, dtype=pl.Boolean),
        headwater=(pl.col("n_upstream") == 0) if "n_upstream" in df.columns else pl.lit(False),
    )
    if canal_col is None:
        gaps.append("canal column missing: canal context unknown; 'always' ET thresholds used.")
    if river_col is None:
        gaps.append("river column missing: ctx_no_river not evaluated.")
    if "soge_dev" not in df.columns:
        gaps.append("soge_dev missing: s_soge_stage cannot fire.")
        df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64))

    # pooled-percentile thresholds over the district (as the KG rule specifies)
    p25, p10 = df["dg_share"].quantile(0.25), df["dg_share"].quantile(0.10)
    gw_fire, gw_sev = min(p25, -0.1), min(p10, -0.2)
    n75, n90 = df["dg_neg_frac"].quantile(0.75), df["dg_neg_frac"].quantile(0.90)
    n90 = n90 if n90 > n75 else n75 + 1e-6

    canal_present = (~pl.col("no_canal")).fill_null(False)
    df = df.with_columns(
        s_soge_stage=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg_years=grade(pl.col("dg_neg_frac"), n75, n90),
        ctx_hard_rock=(pl.col("aquifer") == "hard_rock").cast(pl.Float64),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        ctx_dry_channel=(pl.col("no_canal") & pl.col("no_river")).fill_null(False),
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.30).otherwise(1.15)),
    )
    s, ctx = pl.col, lambda c: pl.col(c) > 0
    over = ((ctx("s_soge_stage") & (ctx("ctx_hard_rock") | ctx("ctx_high_ci") | pl.col("headwater")
                                     | pl.col("ctx_dry_channel") | ctx("s_gw_deficit") | ctx("s_dg_neg_years")))
            | (ctx("s_gw_deficit") & ctx("s_dg_neg_years")))
    df = df.with_columns(
        over_extraction=over,
        over_extraction_int=pl.when(over).then(
            100 * pl.max_horizontal(s("s_soge_stage"), pl.min_horizontal(s("s_gw_deficit"), s("s_dg_neg_years")))
            * (0.75 + 0.25 * pl.max_horizontal(s("ctx_hard_rock"), s("ctx_high_ci"), s("headwater").cast(pl.Float64)))
        ).otherwise(0.0),
        wb_deficit=ctx("s_et_excess"),
        wb_deficit_int=100 * s("s_et_excess") * (0.8 + 0.2 * s("no_canal").fill_null(False).cast(pl.Float64)),
    )
    # drinking_water.salinity (ungrounded rule)
    if {"total_hhd", "total_hhd_having_piped_water_connection"} <= set(df.columns):
        df = df.with_columns(piped_water_coverage=s("total_hhd_having_piped_water_connection") / s("total_hhd"))
        df = df.with_columns(s_low_piped=grade(s("piped_water_coverage"), 0.5, 0.2, "low"))
    else:
        gaps.append("piped-water columns missing: salinity intensity uses s_saline only.")
        df = df.with_columns(s_low_piped=pl.lit(0.0))
    saline = (s("aquifer") == "saline").cast(pl.Float64)
    df = df.with_columns(salinity=saline > 0, salinity_int=60 * saline + 40 * saline * s("s_low_piped"))
    df = df.with_columns(priority=pl.max_horizontal("over_extraction_int", "wb_deficit_int", "salinity_int"))

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(16); pl.Config.set_fmt_str_lengths(30)
    print("=" * 95)
    print(f"BRIEFING - District {args.district}: {df.height} micro-watersheds, data years {df['y0'].min()}-{df['y1'].max()}")
    for g in gaps:
        print("NOTE:", g)
    print("NOTE: groundwater recharge, canal seepage and market/policy pull have no indicator (not measurable).")

    print("\n1. GROUNDWATER SITUATION")
    if "class_name" in df.columns:
        print("  Block groundwater category (CGWB, share of MWS):",
              dict(df.group_by("class_name").len().sort("len", descending=True).iter_rows()))
    print(f"  Aquifer contexts: {dict(df.group_by('aquifer').len().iter_rows())}")
    print(df.select(
        pl.col("precip_mean").median().alias("rain_mm_median"), pl.col("precip_cv").median().alias("rain_cv"),
        pl.col("dg_mean").median().alias("dg_mm_yr_median"), pl.col("dg_share").median().alias("dg_share_median"),
        pl.col("dg_neg_frac").median().alias("yrs_loss_share"), pl.col("et_p_ratio").median().alias("et_p_median"),
        pl.col("soge_dev").median().alias("soge_stage_median"),
    ))
    print(f"  Thresholds used: s_gw_deficit fires at dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); "
          f"s_dg_neg_years fires at dg_neg_frac >= {n75:.2f} (severe {n90:.2f})")
    for c, lab in [("over_extraction", "Groundwater over-extraction"), ("wb_deficit", "Water use exceeds rainfall (ET>P)"),
                   ("salinity", "Saline groundwater")]:
        n = df.filter(pl.col(c)).height
        n_sev = df.filter(pl.col(f"{c}_int") >= 70).height
        print(f"  {lab:38s}: {n:5d} MWS ({100 * n / df.height:.0f}%), severe (intensity >= 70): {n_sev}")

    print("\n  Year-by-year district picture (median over MWS):")
    print(an.group_by("year").agg(rain_mm=pl.col("precipitation").median(), et_mm=pl.col("et").median(),
                                  dg_mm=pl.col("delta_g").median(), share_mws_losing=(pl.col("delta_g") < 0).mean())
          .sort("year"))

    print("\n2. SEASONAL WATER STRESS")
    try:
        sub = view.sub_annual.df()
        need = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub.columns]
        if "sub_annual_date" in sub.columns and need:
            m = sub.with_columns(month=pl.col("sub_annual_date").cast(pl.Date).dt.month())
            mon = m.group_by(["mws_id", "month"]).agg([pl.col(c).mean() for c in need]) \
                   .group_by("month").agg([pl.col(c).median() for c in need]).sort("month")
            if {"precipitation", "et"} <= set(need):
                mon = mon.with_columns(p_minus_et=pl.col("precipitation") - pl.col("et"))
            print("  Monthly climatology (district median of MWS means; units as in CoRE Stack):")
            print(mon)
            print("  Months with P - ET < 0 are deficit months: soil and groundwater must supply ET.")
        else:
            print("  sub-annual hydro columns missing; monthly pattern skipped.")
    except Exception as exc:  # sub-annual data may not be present for every AoI
        print(f"  sub-annual data unavailable ({exc}); monthly pattern skipped.")
    if swb_ok:
        t = df.select(pl.col("swb_kharif_ha").sum(), pl.col("swb_rabi_ha").sum(), pl.col("swb_zaid_ha").sum()).row(0)
        print(f"  Surface water bodies (mean ha, district total): kharif {t[0]:.0f}, rabi {t[1]:.0f}, zaid/summer {t[2]:.0f}"
              f" -> {100 * t[1] / max(t[0], 1e-9):.0f}% survives to rabi, {100 * t[2] / max(t[0], 1e-9):.0f}% to summer")
        df = df.with_columns(summer_water_frac=pl.col("swb_zaid_ha") / pl.col("swb_kharif_ha"))
    else:
        print("  swb seasonal areas missing; surface-water seasonality skipped.")

    print("\n3. PRIORITY AREAS FOR INTERVENTION")
    if "tehsil" in df.columns:
        print("  By tehsil:")
        print(df.group_by("tehsil").agg(
            n_mws=pl.len(), over_extraction_pct=100 * pl.col("over_extraction").mean(),
            et_gt_p_pct=100 * pl.col("wb_deficit").mean(), saline_pct=100 * pl.col("salinity").mean(),
            median_priority=pl.col("priority").median(), severe_mws=(pl.col("priority") >= 70).sum(),
        ).sort("median_priority", descending=True))
    cols = [c for c in ["mws_id", "tehsil", "aquifer", "priority", "over_extraction_int", "wb_deficit_int", "salinity_int",
                        "soge_dev", "dg_share", "dg_neg_frac", "et_p_ratio", "ci_mean", "runoff_ratio",
                        "summer_water_frac", "piped_water_coverage"] if c in df.columns]
    print(f"  Top {args.top} MWS by priority (max condition intensity):")
    print(df.sort("priority", descending=True).select(cols).head(args.top))
    print("  Suggested response by driver: over-extraction -> demand management + recharge where runoff_ratio is "
          "material; ET>P without canal -> crop-water budgeting (e009); saline -> rainwater harvesting / piped supply.")


if __name__ == "__main__":
    main()
```
Section 1 is the groundwater picture: CGWB block categories, median storage indicators, and how many MWS meet the over-extraction, ET>P and salinity rules. Intensity is on a 0–100 scale and counts as severe at 70 or above.
The year-by-year table shows whether storage losses (negative dg, and the share of MWS losing storage) follow the dry years.
Section 2 is the seasonal pattern. Months with negative P−ET are deficit months, and the kharif→rabi→summer surface-water survival percentages show when water bodies run dry.
Section 3 ranks tehsils and then MWS by the strongest condition. The driver columns (soge_dev, dg_share, et_p_ratio, salinity) indicate which kind of intervention fits each MWS.
The NOTE lines list missing columns and unmeasurable concepts (such as recharge) that limit the conclusions.
