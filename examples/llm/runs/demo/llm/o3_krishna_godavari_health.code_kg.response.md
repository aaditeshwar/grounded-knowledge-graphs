```python
#!/usr/bin/env python3
"""
Krishna vs Godavari: hydrological health over the last decade. Which basin is under more stress, and why?

KG-grounded design
  Stress = derived SEFT conditions, evaluated per micro-watershed (MWS) and compared between basins:
    - groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio HIGH; fires 1.0 / severe 1.15,
      or 1.15 / 1.3 where canal_present (imported water lets ET exceed rain without mining storage).
    - groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092): soge_stage (70/100),
      dg_share LOW (pooled 25th/10th pct, limited by -0.1/-0.2), dg_neg_frac HIGH (pooled 75th/90th pct),
      contexts hard rock, high CI (ci_mean 1.5/1.8), headwater, no canal & no river.
  "Why" = drivers of groundwater storage from enumerate_causes, compared between basins IN THEIR CONTEXTS:
    rainfall (e002 +; precip_mean, rain_norm), monsoon variability (e003 -, hard rock only; precip_cv),
    extraction via cropping intensity (e006 -> e007, no_canal only; ci_mean, ci_slope, irr_share),
    ET (e009 -, no_canal only; et_p_ratio, et_slope), canal irrigation (e017). Tree cover (e027) is unclear.
  Not measurable (no indicator): groundwater recharge, canal seepage, market/policy pull.
  Pooled-percentile thresholds are computed on BOTH basins together so the comparison is fair.

Assumptions: "last decade" = the last 10 agricultural years present; canal/river columns 'canal_n'/'river_n'
(names uncertain); system gates (irrigation-source shares) skipped; cropping-share columns as listed.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as sps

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


def load_basin(data, basin):
    view = AoI(data, basin_name=basin).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g"], f"{basin} annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], f"{basin} static")
    return st.with_columns(basin=pl.lit(basin)), an.with_columns(basin=pl.lit(basin))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basins", nargs=2, default=["Krishna", "Godavari"])
    args = ap.parse_args()

    AoI.register(MWSEntity)
    parts = [load_basin(args.data, b) for b in args.basins]
    st = pl.concat([p[0] for p in parts], how="diagonal_relaxed")
    an = pl.concat([p[1] for p in parts], how="diagonal_relaxed")
    years = sorted(an["year"].unique().drop_nulls().to_list())[-10:]
    an = an.filter(pl.col("year").is_in(years))
    notes = ["System gates (sys_irrigated, sys_gw_users) skipped: irrigation-source shares not in CoRE Stack."]

    xc = pl.col("year") - pl.col("year").mean()
    slope = lambda e: (xc * (e - e.mean())).sum() / (xc * xc).sum()
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        pl.col("delta_g").sort_by("year").tail(3).mean().alias("dg_late_mean"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        slope(pl.col("et")).alias("et_slope"),
    ]
    if "cropping_intensity" in an.columns:
        aggs += [pl.col("cropping_intensity").mean().alias("ci_mean"), slope(pl.col("cropping_intensity")).alias("ci_slope")]
    else:
        notes.append("cropping_intensity missing: ci drivers and ctx_high_ci skipped.")
    cc = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if all(c in an.columns for c in cc):
        irr = pl.col(cc[1]) + pl.col(cc[2]) + pl.col(cc[3])
        aggs.append((irr / (irr + pl.col(cc[0]))).mean().alias("irr_share"))
    if "tree_forest_area" in an.columns:
        aggs.append(pl.col("tree_forest_area").mean().alias("tree_ha"))
    per = an.group_by(["basin", "mws_id"]).agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        canal_col, river_col] if c and c in st.columns]
    df = per.join(st.select(keep).unique("mws_id"), on="mws_id", how="left")
    if "tree_ha" in df.columns:
        df = df.with_columns(f_forest=pl.col("tree_ha") / pl.col("area_ha"))
    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
        gw_category=soge_cls.str.replace_all("-", " ").str.to_lowercase(),
        headwater=(pl.col("n_upstream") == 0) if "n_upstream" in df.columns else pl.lit(False),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(False),
    ).with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
    )
    if canal_col is None: notes.append("canal column missing: canal context unknown; 'always' ET thresholds used.")
    if river_col is None: notes.append("river column missing: ctx_no_river treated as false.")
    if "soge_dev" not in df.columns:
        notes.append("soge_dev missing: s_soge_stage cannot fire."); df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64))

    # ---- conditions (pooled percentiles over both basins) ----
    gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
    n_fire, n_sev = df["dg_neg_frac"].quantile(0.75), max(df["dg_neg_frac"].quantile(0.90), df["dg_neg_frac"].quantile(0.75) + 1e-6)
    cp = pl.col("canal") == "canal_present"
    df = df.with_columns(
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(cp).then(1.15).otherwise(1.0), pl.when(cp).then(1.3).otherwise(1.15)),
        s_soge_stage=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg_years=grade(pl.col("dg_neg_frac"), n_fire, n_sev),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        ctx_hard_rock=(pl.col("aquifer") == "hard_rock").cast(pl.Float64),
    )
    p = lambda c: pl.col(c) > 0
    over = ((p("s_soge_stage") & (p("ctx_hard_rock") | p("ctx_high_ci") | pl.col("headwater")
                                   | ((pl.col("canal") == "no_canal") & pl.col("no_river")) | p("s_gw_deficit") | p("s_dg_neg_years")))
            | (p("s_gw_deficit") & p("s_dg_neg_years")))
    df = df.with_columns(
        wb_deficit=p("s_et_excess"),
        wb_deficit_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)),
        over_extraction=over,
        over_extraction_int=pl.when(over).then(100 * pl.max_horizontal(
            pl.col("s_soge_stage"), pl.min_horizontal("s_gw_deficit", "s_dg_neg_years"))
            * (0.75 + 0.25 * pl.max_horizontal("ctx_hard_rock", "ctx_high_ci", pl.col("headwater").cast(pl.Float64)))).otherwise(0.0),
    ).with_columns(stress_int=pl.max_horizontal("wb_deficit_int", "over_extraction_int"))

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(16)
    print("=" * 95)
    print(f"{args.basins[0]} vs {args.basins[1]}, years {years[0]}-{years[-1]}; MWS: "
          f"{dict(df.group_by('basin').len().iter_rows())}")
    for n in notes: print("NOTE:", n)
    print("NOT MEASURABLE (no KG indicator): groundwater recharge, canal seepage, market/policy pull.")
    print(f"Pooled thresholds: dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); dg_neg_frac >= {n_fire:.2f} (severe {n_sev:.2f})")

    print("\n[1] Stress conditions by basin (area-weighted shares use MWS area)")
    print(df.group_by("basin").agg(
        n=pl.len(),
        wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
        over_extraction_pct=100 * pl.col("over_extraction").mean(),
        over_extraction_area_pct=100 * (pl.col("over_extraction") * pl.col("area_ha")).sum() / pl.col("area_ha").sum(),
        severe_any_pct=100 * (pl.col("stress_int") >= 70).mean(),
        stress_int_mean=pl.col("stress_int").mean(),
    ).sort("basin"))
    a, b = (df.filter(pl.col("basin") == x)["stress_int"].to_numpy() for x in args.basins)
    u = sps.mannwhitneyu(a, b)
    print(f"  Mann-Whitney on stress intensity: p={u.pvalue:.2g}")

    print("\n[2] Health indicators by basin (medians)")
    ind = [c for c in ["precip_mean", "rain_norm", "precip_cv", "dg_mean", "dg_share", "dg_neg_frac", "dg_late_mean",
                       "et_p_ratio", "et_slope", "ci_mean", "ci_slope", "irr_share", "soge_dev", "f_forest"] if c in df.columns]
    print(df.group_by("basin").agg([pl.col(c).median() for c in ind]).sort("basin"))
    if "gw_category" in df.columns:
        print("  CGWB block categories (% of MWS):")
        print(df.group_by(["basin", "gw_category"]).len().with_columns(
            pct=100 * pl.col("len") / pl.col("len").sum().over("basin")).sort(["basin", "pct"], descending=[False, True]))

    print("\n[3] Trend over the decade: median delta_g, ET and share of MWS losing storage per year")
    print(an.group_by(["basin", "year"]).agg(rain=pl.col("precipitation").median(), et=pl.col("et").median(),
                                             dg=pl.col("delta_g").median(), losing=(pl.col("delta_g") < 0).mean())
          .pivot(on="basin", index="year", values=["rain", "dg", "losing"]).sort("year"))

    print("\n[4] WHY: compare drivers within the contexts where each KG edge holds")
    ctx_tab = df.group_by(["basin", "aquifer", "canal"]).len().with_columns(pct=100 * pl.col("len") / pl.col("len").sum().over("basin"))
    print("  context mix:"); print(ctx_tab.sort(["basin", "pct"], descending=[False, True]))
    drivers = [
        ("e002 rainfall (+)", "precip_mean", None),
        ("e003 monsoon variability (-) [hard rock]", "precip_cv", pl.col("aquifer") == "hard_rock"),
        ("e006>e007 cropping intensity (-) [no canal]", "ci_mean", pl.col("canal") == "no_canal"),
        ("e009 ET/P (-) [no canal]", "et_p_ratio", pl.col("canal") == "no_canal"),
        ("e017 ET/P with canal (raises ET, not storage loss)", "et_p_ratio", pl.col("canal") == "canal_present"),
    ]
    for label, col, cond in drivers:
        if col not in df.columns: continue
        sub = df.filter(cond) if cond is not None else df
        rows = []
        for bsn in args.basins:
            s = sub.filter(pl.col("basin") == bsn).drop_nulls([col, "dg_share"])
            rho = sps.spearmanr(s[col], s["dg_share"])[0] if s.height > 10 else np.nan
            rows.append(f"{bsn}: median {s[col].median() if s.height else float('nan'):.3f}, rho(dg_share)={rho:+.2f}, n={s.height}")
        print(f"  {label:50s} | " + " | ".join(rows))
    print("  Expected KG signs on storage: rainfall +, variability - (hard rock), cropping intensity - (no canal), ET/P - (no canal).")

    print("\n[5] Verdict inputs")
    summ = df.group_by("basin").agg(stress=pl.col("stress_int").mean(), dg_share=pl.col("dg_share").median()).sort("stress", descending=True)
    worse = summ["basin"][0]
    print(f"  Higher mean stress intensity: {worse}. Read [4] for which drivers differ in the relevant contexts.")


if __name__ == "__main__":
    main()
```
[1] gives the headline comparison: the share of MWS (and of area) meeting each KG stress rule and the mean stress intensity (0–100, severe at 70 or above). The Mann-Whitney p-value says whether the difference between the basins is more than noise.
[2] and [3] show which basin is drier or has been losing storage and adding ET over the decade.
[4] explains the "why". For each driver it compares the basins only in the context where the KG edge holds, for example cropping intensity in no-canal MWS and rainfall variability in hard rock. A larger driver value combined with a rho of the expected sign points to that mechanism.
Recharge is not measured. The over-extraction thresholds use percentiles pooled over both basins, so the classification is comparable between them.
