```python
#!/usr/bin/env python3
"""
Water balance of drought-prone micro-watersheds (MWS) in India, CoRE Stack via CoRE Lens.

Plan (from the KG clarification):
  1. Identify "drought-prone" MWS with the SEFT rule drought.kharif_drought
     (signals dr_modsev_mean, dr_years_modsev4, dr_modsev_max, dry_spell_years3,
     plus at least one rainfall-limitation context).
  2. Describe their annual water balance: P, ET, runoff, delta_g and the closure residual.
  3. Diagnose groundwater.water_balance_deficit (et_p_ratio, canal-dependent thresholds, e045, e017).
  4. Read groundwater storage through dg_mean / dg_share / dg_neg_frac (o031, o033, o034).
  5. Test the context-bound edge e009 (ET -> -groundwater storage, only where canal = no_canal):
     expect a NEGATIVE association between et_p_ratio and dg_share in no_canal MWS, and a weaker or
     absent one where a canal exists (e017: canal water lets ET exceed rain without mining storage).

Assumptions (stated, check them):
  - "Drought-prone regions of India" = MWS in the dryland states below (override with --states);
    within them the KG drought rule, not the state, decides which MWS are drought-prone.
  - Column names are the probable CoRE Lens names; the script stops with a clear message if one is missing.
  - Canal count column is 'canal_n' (name uncertain). If absent, canal context is unknown and the
    "always" thresholds are used; this is printed.
  - System gates (sys_cropland, sys_irrigated) need irrigation-source shares not in CoRE Stack: skipped.
"""
import argparse
import sys

import polars as pl
from scipy import stats as sps

from core_lens import AoI
from core_lens.entities import MWSEntity

DRYLAND_STATES = ["Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Andhra Pradesh",
                  "Telangana", "Madhya Pradesh", "Tamil Nadu"]


def require(df: pl.DataFrame, cols, label):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        sys.exit(f"ERROR [{label}]: missing column(s) {missing}.\nAvailable: {sorted(df.columns)}")


def first_present(df: pl.DataFrame, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None


def grade(x: pl.Expr, fire, severe, direction="high") -> pl.Expr:
    """SEFT signal grading: 0 below threshold, 0.5 at it, rising linearly to 1 at severe."""
    fire = fire if isinstance(fire, pl.Expr) else pl.lit(fire)
    severe = severe if isinstance(severe, pl.Expr) else pl.lit(severe)
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return (pl.when(x.is_null()).then(None)
            .when(~hit).then(0.0)
            .otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac)))


def slope(col: str, x: str = "year") -> pl.Expr:
    """OLS slope per year inside a group_by."""
    xc = pl.col(x) - pl.col(x).mean()
    yc = pl.col(col) - pl.col(col).mean()
    return (xc * yc).sum() / (xc * xc).sum()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="DATA_ROOT", help="CoRE Stack data root")
    ap.add_argument("--states", nargs="+", default=DRYLAND_STATES, help="states treated as drought-prone region")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, state=args.states)
    view = aoi.mws
    static = view.static.df()
    annual = view.annual.df()

    require(annual, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g",
                     "moderate", "severe", "dry_spell"], "annual")
    require(static, ["mws_id", "rain_factor"], "static")

    canal_col = first_present(static, ["canal_n", "n_canals"])
    kharif_col = "precipitation_kharif" if "precipitation_kharif" in annual.columns else None
    aq_col = first_present(static, ["aquifer_class"])
    soge_col = first_present(static, ["class_name"])
    up_col = first_present(static, ["n_upstream"])
    notes = []
    if canal_col is None:
        notes.append("Canal count column not found: canal context unknown, 'always' et_p_ratio thresholds used, e009 test skipped.")
    if kharif_col is None:
        notes.append("precipitation_kharif missing: kharif_rain_share part of ctx_low_kharif_rain not evaluated.")

    # ---- per-MWS indicators over the years (indicator definitions in the KG notes) ----
    ann = annual.with_columns(dr_ms=pl.col("moderate") + pl.col("severe"))
    aggs = [
        pl.len().alias("n_years"),
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),            # o001
        pl.col("precipitation").min().alias("precip_min"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),  # o003
        pl.col("et").mean().alias("et_mean"),
        pl.col("runoff").mean().alias("runoff_mean"),
        pl.col("delta_g").mean().alias("dg_mean"),                       # o031
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),             # o034 (sign -)
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),       # o040
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        slope("et").alias("et_slope"),                                   # o041
        pl.col("dr_ms").mean().alias("dr_modsev_mean"),
        (pl.col("dr_ms") >= 4).sum().alias("dr_years_modsev4"),
        pl.col("dr_ms").max().alias("dr_modsev_max"),
        (pl.col("dry_spell") >= 3).sum().alias("dry_spell_years3"),
    ]
    if kharif_col:
        aggs.append((pl.col(kharif_col).sum() / pl.col("precipitation").sum()).alias("kharif_rain_share"))
    per = ann.group_by("mws_id").agg(aggs)

    keep = ["mws_id", "rain_factor"] + [c for c in ["state", "district", canal_col, aq_col, soge_col, up_col] if c]
    df = per.join(static.select(list(dict.fromkeys(keep))), on="mws_id", how="left")

    df = df.with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),        # o002
        dg_share=pl.col("dg_mean") / pl.col("precip_mean"),             # o033
        wb_residual=pl.col("precip_mean") - pl.col("et_mean") - pl.col("runoff_mean") - pl.col("dg_mean"),
    )
    # ---- contexts ----
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid"))
        .when(pl.col("rain_norm").is_not_null()).then(pl.lit("humid")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present"))
               .when(pl.col(canal_col) == 0).then(pl.lit("no_canal")) if canal_col else pl.lit("unknown")),
        headwater=(pl.col(up_col) == 0) if up_col else pl.lit(False),
    )

    # ---- drought.kharif_drought (partly grounded: e046, e094) ----
    semi = pl.col("rainfall") == "semi_arid"
    low_kharif = (pl.col("rain_norm") < 600)
    if kharif_col:
        low_kharif = low_kharif | (pl.col("kharif_rain_share") < 0.66)
    df = df.with_columns(
        s_drought_weeks=grade(pl.col("dr_modsev_mean"),
                              pl.when(semi).then(3.5).otherwise(3.0), pl.when(semi).then(6.0).otherwise(5.0)),
        s_drought_years=grade(pl.col("dr_years_modsev4").cast(pl.Float64), 5, 7),
        s_drought_worst=grade(pl.col("dr_modsev_max").cast(pl.Float64), 9, 13),
        s_dry_spells=grade(pl.col("dry_spell_years3").cast(pl.Float64), 4, 6),
        ctx_low_kharif_rain=low_kharif.fill_null(False),
        ctx_runoff_loss=(pl.col("runoff_ratio") > 0.2).fill_null(False),
        ctx_dry_year=(pl.col("precip_min") < 400).fill_null(False),
        ctx_semi_arid=semi.fill_null(False),
    )
    stress_any = ((pl.col("s_drought_weeks") > 0) | (pl.col("s_drought_years") > 0) | (pl.col("s_drought_worst") > 0)
                  | ((pl.col("s_dry_spells") > 0) & pl.col("ctx_semi_arid")))
    ctx_n = (pl.col("ctx_low_kharif_rain").cast(pl.Int8) + pl.col("ctx_runoff_loss").cast(pl.Int8)
             + pl.col("ctx_dry_year").cast(pl.Int8))
    df = df.with_columns(drought_prone=(stress_any & (ctx_n >= 1)).fill_null(False))
    df = df.with_columns(
        drought_intensity=pl.when(pl.col("drought_prone")).then(
            100 * pl.max_horizontal("s_drought_weeks", "s_drought_years", "s_drought_worst",
                                    pl.min_horizontal("s_dry_spells", pl.col("ctx_semi_arid").cast(pl.Float64)))
            * (0.8 + 0.2 * pl.max_horizontal("s_dry_spells", pl.col("headwater").cast(pl.Float64)))).otherwise(0.0)
    )

    # ---- groundwater.water_balance_deficit (grounded: e045, e017) ----
    canal_present = pl.col("canal") == "canal_present"
    df = df.with_columns(
        s_et_excess=grade(pl.col("et_p_ratio"),
                          pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.30).otherwise(1.15)),
    ).with_columns(
        wb_deficit=(pl.col("s_et_excess") > 0).fill_null(False),
        wb_deficit_intensity=100 * pl.col("s_et_excess").fill_null(0)
        * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)),
    )

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(40)
    print("=" * 90)
    print(f"AoI: states {args.states}; MWS with data: {df.height}; years {df['y0'].min()}-{df['y1'].max()}")
    for n in notes:
        print("NOTE:", n)
    print("NOTE: system gates sys_cropland / sys_irrigated need irrigation-source shares not in CoRE Stack: skipped.")
    print("NOT MEASURABLE (no KG indicator): groundwater recharge, canal/field seepage, market/policy pull to "
          "water-intensive crops. Recharge is only inferred from rainfall (e002) and delta_g (e088).")

    dp = df.filter(pl.col("drought_prone"))
    print(f"\n[1] Drought-prone MWS (drought.kharif_drought holds): {dp.height} of {df.height} "
          f"({100 * dp.height / max(df.height, 1):.1f}%)")
    if "state" in df.columns:
        print(df.group_by("state").agg(n=pl.len(), drought_prone_pct=100 * pl.col("drought_prone").mean())
              .sort("drought_prone_pct", descending=True))

    print("\n[2] Mean annual water balance (mm/yr) by drought status and canal context")
    wb = (df.group_by(["drought_prone", "canal"]).agg(
        n=pl.len(), P=pl.col("precip_mean").mean(), ET=pl.col("et_mean").mean(),
        runoff=pl.col("runoff_mean").mean(), dG=pl.col("dg_mean").mean(),
        residual=pl.col("wb_residual").mean(), et_p=pl.col("et_p_ratio").median(),
        runoff_ratio=pl.col("runoff_ratio").median(), dg_share=pl.col("dg_share").median(),
        dg_neg_frac=pl.col("dg_neg_frac").median(), wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
    ).sort(["drought_prone", "canal"], descending=[True, False]))
    print(wb)
    print("  residual = P - ET - runoff - dG; large |residual| means the modelled components do not close.")

    print("\n[3] Water balance deficit (ET > P) inside drought-prone MWS by rainfall regime")
    print(dp.group_by("rainfall").agg(
        n=pl.len(), wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
        et_p_median=pl.col("et_p_ratio").median(), dg_mean_median=pl.col("dg_mean").median(),
        dg_neg_frac_median=pl.col("dg_neg_frac").median(), et_slope_median=pl.col("et_slope").median(),
    ).sort("rainfall"))

    # ---- e009 test: within canal classes, separately; expected negative only for no_canal ----
    print("\n[4] e009 check: Spearman(et_p_ratio, dg_share) within drought-prone MWS, by canal class")
    print("    expected: negative where canal = no_canal (ET beyond rain is drawn from storage); "
          "weaker where canal_present (e017 imported water)")
    if canal_col is None:
        print("    skipped: no canal column")
    else:
        for cls in ["no_canal", "canal_present"]:
            sub = dp.filter((pl.col("canal") == cls)).drop_nulls(["et_p_ratio", "dg_share"])
            if sub.height < 10:
                print(f"    {cls:14s}: n={sub.height} too few"); continue
            rho, p = sps.spearmanr(sub["et_p_ratio"].to_numpy(), sub["dg_share"].to_numpy())
            verdict = "consistent with e009" if (cls == "no_canal" and rho < 0 and p < 0.05) else ""
            print(f"    {cls:14s}: n={sub.height:6d} rho={rho:+.3f} p={p:.2g} {verdict}")

    print("\n[5] Rainfall drivers of storage in drought-prone MWS (e002 +, e003 - only in hard rock)")
    for label, sub in [("all", dp)] + ([("hard_rock", dp.filter(pl.col(aq_col) == "Hard Rock")),
                                        ("alluvium", dp.filter(pl.col(aq_col) == "Alluvium"))] if aq_col else []):
        for x, exp in [("precip_mean", "+"), ("precip_cv", "-")]:
            s = sub.drop_nulls([x, "dg_share"])
            if s.height >= 10:
                rho, p = sps.spearmanr(s[x].to_numpy(), s["dg_share"].to_numpy())
                print(f"    {label:10s} {x:12s} vs dg_share: rho={rho:+.3f} p={p:.2g} (KG expects {exp})")

    print("\n[6] 20 drought-prone MWS with the most intense water balance deficit")
    cols = [c for c in ["mws_id", "state", "district", "rainfall", "canal", "precip_mean", "et_mean", "et_p_ratio",
                        "dg_mean", "dg_share", "dg_neg_frac", "drought_intensity", "wb_deficit_intensity"] if c in dp.columns]
    print(dp.sort(["wb_deficit_intensity", "dg_share"], descending=[True, False]).select(cols).head(20))


if __name__ == "__main__":
    main()
```
Section [1] counts drought-prone MWS by the KG drought rule and [2] compares the water-balance terms (mm/yr) of drought-prone and other MWS, split by canal access. A positive residual means the modelled components do not account for all the rain.
In [3], wb_deficit_pct is the share of MWS where ET exceeds rainfall (et_p_ratio above 1.0, or above 1.15 where there is a canal), and a negative dg_mean or dg_share means storage is falling.
In [4], a significantly negative rho in no_canal MWS supports e009 (ET beyond rainfall is drawn from groundwater storage). A weaker rho where a canal exists is what e017 predicts.
Section [6] lists the MWS to check first. Groundwater recharge itself is not measured; it is only inferred from rainfall and delta_g.
