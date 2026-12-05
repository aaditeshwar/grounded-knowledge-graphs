```python
#!/usr/bin/env python3
"""
Godavari basin: which micro-watersheds (MWS) are most water-stressed, and how does stress vary by season?

KG-grounded design: one SEFT condition per season, plus the annual water balance.
  - Annual: groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio HIGH, fires 1.0 / severe 1.15,
    or 1.15 / 1.3 where canal_present; intensity * (0.8 + 0.2 * no_canal).
  - Kharif (monsoon): drought.kharif_drought (partly grounded; e046, e094): dr_modsev_mean (3/5; 3.5/6 if
    semi-arid), dr_years_modsev4 (5/7), dr_modsev_max (9/13), dry_spell_years3 (4/6, with semi-arid), and >=1 of
    low kharif rain, runoff loss (runoff_ratio > 0.2), very dry year (< 400 mm).
  - Rabi (post-monsoon): irrigation.rabi_water_shortfall (partly grounded; e061, e016): rabi_kharif_water LOW
    (0.995 / 0.5) AND >=1 of [swb shrinking (swb_slope_pct -3/-8) or rabi swb shrinking (-5/-10)],
    [soge_stage 70/100 or dg_share LOW (pooled 25th/10th, limited -0.1/-0.2)], [no canal and no river],
    [few NREGA water works] - AND flat terrain (ctx_flat).
  - Summer (zaid): no KG condition was given for summer; it is DESCRIBED (not scored) with the share of kharif
    water-body area still holding water in zaid and the seasonal P - ET from the sub-annual series.
  Overall stress = max of the scored intensities (0-100, severe at 70).

Assumptions / gaps: ctx_low_nrega_water has no threshold in the KG notes, so it is NOT used (reported);
canal/river columns 'canal_n'/'river_n' (uncertain); terrain areas in % of MWS; system gates (sys_irrigated,
sys_cropland, sys_irrigated_cropland) need irrigation-source shares not in CoRE Stack: skipped.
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
    fire = fire if isinstance(fire, pl.Expr) else pl.lit(fire)
    severe = severe if isinstance(severe, pl.Expr) else pl.lit(severe)
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return pl.when(x.is_null()).then(0.0).when(~hit).then(0.0).otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "moderate", "severe", "dry_spell"], "annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], "static")
    gaps = ["ctx_low_nrega_water: no threshold in the KG notes, not used.",
            "System gates skipped (irrigation-source shares not in CoRE Stack).",
            "Summer (zaid) stress: no KG condition supplied; described only."]

    xc = pl.col("year") - pl.col("year").mean()
    slope = lambda e: (xc * (e - e.mean())).sum() / (xc * xc).sum()
    an = an.with_columns(dr_ms=pl.col("moderate") + pl.col("severe"))
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"), pl.col("precipitation").min().alias("precip_min"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        pl.col("dr_ms").mean().alias("dr_modsev_mean"), (pl.col("dr_ms") >= 4).sum().alias("dr_years_modsev4"),
        pl.col("dr_ms").max().alias("dr_modsev_max"), (pl.col("dry_spell") >= 3).sum().alias("dry_spell_years3"),
    ]
    if "precipitation_kharif" in an.columns:
        aggs.append((pl.col("precipitation_kharif").sum() / pl.col("precipitation").sum()).alias("kharif_rain_share"))
    else:
        gaps.append("precipitation_kharif missing: kharif_rain_share part of ctx_low_kharif_rain not evaluated.")
    swb_ok = {"kharif_area", "rabi_area", "zaid_area", "total_area"} <= set(an.columns)
    if swb_ok:
        k = pl.col("kharif_area")
        aggs += [
            pl.when(k > 0).then(pl.col("rabi_area") / k).mean().alias("rabi_kharif_water"),
            pl.when(k > 0).then(pl.col("zaid_area") / k).mean().alias("zaid_kharif_water"),
            (100 * slope(pl.col("total_area")) / pl.col("total_area").mean()).alias("swb_slope_pct"),
            (100 * slope(pl.col("rabi_area")) / pl.col("rabi_area").mean()).alias("swb_rabi_slope_pct"),
            pl.col("kharif_area").mean().alias("swb_kharif_ha"),
        ]
    else:
        gaps.append("swb seasonal columns missing: rabi shortfall cannot be evaluated.")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "district", "tehsil", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev",
                        "n_upstream", "plain_area", "hill_slope_area", "ridge_area", canal_col, river_col]
            if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left").with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"))
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(None, dtype=pl.Boolean),
        headwater=(pl.col("n_upstream") == 0).fill_null(False) if "n_upstream" in df.columns else pl.lit(False),
    )
    if {"plain_area", "hill_slope_area", "ridge_area"} <= set(df.columns):
        df = df.with_columns(ctx_flat=((pl.col("plain_area") / 100 >= 0.6)
                                       & ((pl.col("hill_slope_area") + pl.col("ridge_area")) / 100 < 0.25)).fill_null(False))
    else:
        gaps.append("terrain columns missing: ctx_flat unknown, rabi shortfall evaluated without the flat-land gate.")
        df = df.with_columns(ctx_flat=pl.lit(True))
    if canal_col is None: gaps.append("canal column missing: 'always' ET thresholds used.")
    if river_col is None: gaps.append("river column missing: [no canal and no river] term not evaluated.")
    if "soge_dev" not in df.columns:
        df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64)); gaps.append("soge_dev missing.")

    # ---- annual: water balance deficit ----
    cp = pl.col("canal") == "canal_present"
    df = df.with_columns(s_et_excess=grade(pl.col("et_p_ratio"), pl.when(cp).then(1.15).otherwise(1.0),
                                           pl.when(cp).then(1.3).otherwise(1.15)))
    df = df.with_columns(annual_wb_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)))

    # ---- kharif: drought ----
    semi = pl.col("rainfall") == "semi_arid"
    low_k = pl.col("rain_norm") < 600
    if "kharif_rain_share" in df.columns:
        low_k = low_k | (pl.col("kharif_rain_share") < 0.66)
    df = df.with_columns(
        s_dw=grade(pl.col("dr_modsev_mean"), pl.when(semi).then(3.5).otherwise(3.0), pl.when(semi).then(6.0).otherwise(5.0)),
        s_dy=grade(pl.col("dr_years_modsev4").cast(pl.Float64), 5, 7),
        s_dmax=grade(pl.col("dr_modsev_max").cast(pl.Float64), 9, 13),
        s_ds=grade(pl.col("dry_spell_years3").cast(pl.Float64), 4, 6),
        semi=semi.cast(pl.Float64),
        n_ctx=low_k.fill_null(False).cast(pl.Int8) + (pl.col("runoff_ratio") > 0.2).fill_null(False).cast(pl.Int8)
        + (pl.col("precip_min") < 400).fill_null(False).cast(pl.Int8),
    )
    kharif = (((pl.col("s_dw") > 0) | (pl.col("s_dy") > 0) | (pl.col("s_dmax") > 0) | ((pl.col("s_ds") > 0) & (pl.col("semi") > 0)))
              & (pl.col("n_ctx") >= 1))
    df = df.with_columns(kharif_int=pl.when(kharif).then(
        100 * pl.max_horizontal("s_dw", "s_dy", "s_dmax", pl.min_horizontal("s_ds", "semi"))
        * (0.8 + 0.2 * pl.max_horizontal(pl.col("s_ds"), pl.col("headwater").cast(pl.Float64)))).otherwise(0.0))

    # ---- rabi: water shortfall ----
    if swb_ok:
        gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
        df = df.with_columns(
            s_drop=grade(pl.col("rabi_kharif_water"), 0.995, 0.5, "low"),
            s_shrink=grade(pl.col("swb_slope_pct"), -3, -8, "low"),
            s_rabi_tr=grade(pl.col("swb_rabi_slope_pct"), -5, -10, "low"),
            s_soge=grade(pl.col("soge_dev"), 70, 100),
            s_gwd=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
            dry_channel=((pl.col("canal") == "no_canal") & pl.col("no_river")).fill_null(False).cast(pl.Float64),
        )
        terms = ((pl.max_horizontal("s_shrink", "s_rabi_tr") > 0).cast(pl.Int8)
                 + (pl.max_horizontal("s_soge", "s_gwd") > 0).cast(pl.Int8) + (pl.col("dry_channel") > 0).cast(pl.Int8))
        rabi = (pl.col("s_drop") > 0) & (terms >= 1) & pl.col("ctx_flat")
        df = df.with_columns(rabi_int=pl.when(rabi).then(100 * pl.col("s_drop") * (0.6 + 0.4 * pl.max_horizontal(
            "s_shrink", "s_rabi_tr", "s_soge", "s_gwd", "dry_channel"))).otherwise(0.0))
    else:
        df = df.with_columns(rabi_int=pl.lit(None, dtype=pl.Float64))

    df = df.with_columns(overall=pl.max_horizontal("annual_wb_int", "kharif_int", pl.col("rabi_int").fill_null(0)))
    df = df.with_columns(dominant=pl.when(pl.col("overall") == 0).then(pl.lit("none"))
                         .when(pl.col("overall") == pl.col("kharif_int")).then(pl.lit("kharif drought"))
                         .when(pl.col("overall") == pl.col("rabi_int")).then(pl.lit("rabi water shortfall"))
                         .otherwise(pl.lit("annual ET>P")))

    pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(18)
    print("=" * 100)
    print(f"Basin {args.basin}: {df.height} MWS, years {an['year'].min()}-{an['year'].max()}")
    for g in gaps: print("NOTE:", g)

    print("\n[1] How many MWS are stressed in each season (intensity > 0; severe >= 70)")
    rows = []
    for lab, c in [("annual: water use exceeds rainfall", "annual_wb_int"), ("kharif: recurrent drought", "kharif_int"),
                   ("rabi: rabi irrigation water shortfall", "rabi_int"), ("any (max)", "overall")]:
        s = df[c].drop_nulls()
        rows.append({"season/condition": lab, "n_stressed": int((s > 0).sum()), "pct": 100 * float((s > 0).mean()) if len(s) else None,
                     "n_severe": int((s >= 70).sum()), "median_if_stressed": s.filter(s > 0).median()})
    print(pl.DataFrame(rows))
    if swb_ok:
        print(f"  summer (described): median share of kharif water-body area still wet in zaid = "
              f"{df['zaid_kharif_water'].median():.2f}; MWS with < 10% left: {(df['zaid_kharif_water'] < 0.1).sum()}")

    print("\n[2] Seasonal profile by rainfall regime and canal access (medians)")
    print(df.group_by(["rainfall", "canal"]).agg(
        pl.len().alias("n"), pl.col("kharif_int").median(), pl.col("rabi_int").median(), pl.col("annual_wb_int").median(),
        *([pl.col("rabi_kharif_water").median(), pl.col("zaid_kharif_water").median()] if swb_ok else []),
        pl.col("et_p_ratio").median(),
    ).sort(["rainfall", "canal"]))

    print("\n[3] Seasonal water balance P - ET by season from the sub-annual series (basin median of MWS)")
    try:
        sub = view.sub_annual
        if {"precipitation", "et"} <= set(sub.columns):
            seas = sub.aggregate(pl.col("precipitation").sum(), pl.col("et").sum(),
                                 *( [pl.col("soil_moisture").mean()] if "soil_moisture" in sub.columns else []), by="season_year").df()
            scol = "season" if "season" in seas.columns else next(c for c in seas.columns if "season" in c)
            print(seas.with_columns(p_minus_et=pl.col("precipitation") - pl.col("et"))
                  .group_by(["mws_id", scol]).agg(pl.col("precipitation", "et", "p_minus_et").mean())
                  .group_by(scol).agg(pl.col("precipitation", "et", "p_minus_et").median(),
                                      deficit_share=(pl.col("p_minus_et") < 0).mean()))
            print("  Negative P-ET seasons draw on soil water, surface storage or groundwater.")
    except Exception as exc:
        print(f"  sub-annual seasonal aggregation unavailable ({exc})")

    print(f"\n[4] Top {args.top} most water-stressed MWS (overall = max seasonal/annual intensity)")
    cols = [c for c in ["mws_id", "district", "tehsil", "rainfall", "canal", "overall", "dominant", "kharif_int", "rabi_int",
                        "annual_wb_int", "et_p_ratio", "dr_modsev_mean", "rabi_kharif_water", "zaid_kharif_water",
                        "soge_dev", "dg_share"] if c in df.columns]
    print(df.sort(["overall", "et_p_ratio"], descending=True, nulls_last=True).select(cols).head(args.top))

    print("\n[5] MWS stressed in more than one season (compound stress)")
    multi = df.with_columns(n_seasons=(pl.col("kharif_int") > 0).cast(pl.Int8) + (pl.col("rabi_int").fill_null(0) > 0).cast(pl.Int8)
                            + (pl.col("annual_wb_int") > 0).cast(pl.Int8))
    print(multi.group_by("n_seasons").len().sort("n_seasons"))
    if "district" in df.columns:
        print(multi.group_by("district").agg(n=pl.len(), compound=(pl.col("n_seasons") >= 2).sum(),
                                             mean_overall=pl.col("overall").mean()).sort("mean_overall", descending=True).head(15))


if __name__ == "__main__":
    main()
```
[1] counts the MWS stressed under each season's KG condition (intensity 0–100, severe at 70 or above). Kharif is scored with recurrent drought, rabi with rabi water shortfall and the year with ET exceeding rainfall. Summer is only described, by how much water-body area survives into zaid.
[2] shows how the seasonal pattern changes with rainfall regime and canal access. Canal MWS can show high ET/P without groundwater mining (e017).
[3] shows which seasons run a P−ET deficit across the basin.
[4] is the ranked answer, and `dominant` names the season that drives each MWS's stress. [5] flags MWS stressed in two or more seasons, which are the highest priority.
The NOTE lines list conditions that could not be fully evaluated, such as the NREGA term with no threshold or missing columns.
