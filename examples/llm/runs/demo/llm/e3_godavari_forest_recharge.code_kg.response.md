```python
#!/usr/bin/env python3
"""
Godavari basin: do micro-watersheds (MWS) with more forest cover show better groundwater recharge,
and has that relationship changed over the past decade?

What the KG says (and therefore what is computed):
  - Tree cover -> groundwater recharge is edge e027 with UNCLEAR sign (infiltration vs. transpiration).
    The data can be evidence about it, not a test of it.
  - Groundwater recharge has NO indicator in CoRE Stack. It is read through what it changes:
    groundwater storage via e088 (dg_mean o031, dg_late_mean o032, dg_share o033) and the block
    stage of extraction via e091 (soge_stage). These are proxies, not recharge itself.
  - Tree cover is measured by f_forest (o042), net_tree_frac (o043), tree_slope_pp (o044).
  - Confounders to control: rainfall (e002, +; precip_mean / rain_norm), monsoon variability
    (e003, -, hard rock only; precip_cv); canal seepage (e015, canal_present only; unmeasurable,
    so stratify by canal); waterbody storage (w003; MWS-level waterbody indicators are not available
    here, so it is NOT controlled and this is reported). Stratify by aquifer and canal.

Method:
  A. Cross-section over all years: partial Spearman of f_forest vs dg_share controlling for
     precip_mean and precip_cv, pooled and within aquifer x canal strata.
  B. Change over time: the same partial correlation computed year by year (forest share of that year vs
     delta_g/precipitation of that year), its OLS trend, and an early vs late window comparison.
  C. Does tree-cover change go with storage change? tree_slope_pp and net_tree_frac vs dg_late_mean - dg_early.

Assumptions: lulc areas and area_ha are in hectares; canal count column is 'canal_n' (uncertain);
"past decade" = the last 10 agricultural years present in the data.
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


def partial_spearman(df: pl.DataFrame, x: str, y: str, controls: list[str]):
    """Spearman partial correlation: correlate rank residuals of x and y after regressing on ranked controls."""
    d = df.drop_nulls([x, y] + controls)
    n = d.height
    if n < max(15, len(controls) + 5):
        return np.nan, np.nan, n
    rx = sps.rankdata(d[x].to_numpy()); ry = sps.rankdata(d[y].to_numpy())
    if controls:
        Z = np.column_stack([np.ones(n)] + [sps.rankdata(d[c].to_numpy()) for c in controls])
        rx = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
        ry = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    r, _ = sps.pearsonr(rx, ry)
    dof = n - 2 - len(controls)
    t = r * np.sqrt(dof / max(1e-12, 1 - r * r))
    p = 2 * sps.t.sf(abs(t), dof)
    return r, p, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    static = view.static.df()
    annual = view.annual.df()

    require(annual, ["mws_id", "year", "precipitation", "delta_g", "tree_forest_area"], "annual")
    require(static, ["mws_id", "area_ha"], "static")
    canal_col = next((c for c in ["canal_n", "n_canals"] if c in static.columns), None)
    notes = []
    if canal_col is None:
        notes.append("canal count column missing: cannot stratify by canal (e015 confounding uncontrolled).")
    if "aquifer_class" not in static.columns:
        notes.append("aquifer_class missing: cannot stratify by aquifer; e003 control only pooled.")

    years = sorted(annual["year"].unique().drop_nulls().to_list())
    last10 = years[-10:]
    ann = annual.filter(pl.col("year").is_in(last10)).join(
        static.select(["mws_id", "area_ha"]), on="mws_id", how="left"
    ).with_columns(
        forest_share=pl.col("tree_forest_area") / pl.col("area_ha"),
        dg_over_p=pl.col("delta_g") / pl.col("precipitation"),
    )

    k = min(3, max(1, len(last10) // 3))
    early_y, late_y = last10[:k], last10[-k:]
    xc = pl.col("year") - pl.col("year").mean()
    per = ann.group_by("mws_id").agg(
        f_forest=pl.col("forest_share").mean(),                                      # o042
        tree_slope_pp=100 * (xc * (pl.col("forest_share") - pl.col("forest_share").mean())).sum() / (xc * xc).sum(),  # o044
        precip_mean=pl.col("precipitation").mean(),                                  # o001
        precip_cv=pl.col("precipitation").std() / pl.col("precipitation").mean(),   # o003
        dg_mean=pl.col("delta_g").mean(),                                            # o031
        dg_share=pl.col("delta_g").mean() / pl.col("precipitation").mean(),          # o033
        dg_early=pl.col("delta_g").filter(pl.col("year").is_in(early_y)).mean(),
        dg_late_mean=pl.col("delta_g").filter(pl.col("year").is_in(late_y)).mean(),  # o032
        n_years=pl.len(),
    ).with_columns(dg_change=pl.col("dg_late_mean") - pl.col("dg_early"))

    scols = ["mws_id", "area_ha"] + [c for c in ["aquifer_class", "class_name", "soge_dev", canal_col,
                                                 "total_tree_cover_increase_area", "total_tree_cover_decrease_area",
                                                 "rain_factor"] if c and c in static.columns]
    df = per.join(static.select(scols), on="mws_id", how="left")
    if {"total_tree_cover_increase_area", "total_tree_cover_decrease_area"} <= set(df.columns):
        df = df.with_columns(net_tree_frac=(pl.col("total_tree_cover_increase_area")
                                            - pl.col("total_tree_cover_decrease_area")) / pl.col("area_ha"))  # o043
    df = df.with_columns(
        aquifer=(pl.when(pl.col("class_name").is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
                 .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
                 .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock"))
                 .otherwise(pl.lit("other"))) if "aquifer_class" in df.columns and "class_name" in df.columns
        else (pl.col("aquifer_class") if "aquifer_class" in df.columns else pl.lit("unknown")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )

    pl.Config.set_tbl_rows(30)
    print("=" * 90)
    print(f"Basin {args.basin}: {df.height} MWS; years used {last10[0]}-{last10[-1]} "
          f"(early window {early_y}, late window {late_y})")
    for n in notes:
        print("NOTE:", n)
    print("NOTE: groundwater RECHARGE has no indicator in CoRE Stack/KG. 'Better recharge' is read through "
          "modelled storage change (dg_share, dg_mean; e088) and block soge_stage (e091). These also reflect "
          "extraction (e007), so they are not recharge itself.")
    print("NOTE: e027 (tree cover -> recharge) has UNCLEAR sign in the KG: results are evidence, not a test.")
    print("NOTE: waterbody storage (w003) is a confounder that is not controlled here.")

    print("\n[A] Cross-section, last decade: f_forest vs storage proxies (partial Spearman, controls: precip_mean, precip_cv)")
    for y in ["dg_share", "dg_mean"] + (["soge_dev"] if "soge_dev" in df.columns else []):
        r, p, n = partial_spearman(df, "f_forest", y, ["precip_mean", "precip_cv"])
        sign_note = "(higher soge_dev = MORE stress)" if y == "soge_dev" else ""
        print(f"  pooled  f_forest ~ {y:9s}: r={r:+.3f} p={p:.2g} n={n} {sign_note}")
    print("  by aquifer x canal stratum (dg_share); precip_cv kept as control only where it matters (e003 hard rock):")
    rows = []
    for (aq, cn), sub in df.group_by(["aquifer", "canal"]):
        ctrls = ["precip_mean", "precip_cv"] if aq == "hard_rock" else ["precip_mean"]
        r, p, n = partial_spearman(sub, "f_forest", "dg_share", ctrls)
        rows.append({"aquifer": aq, "canal": cn, "n": n, "partial_r": r, "p": p,
                     "f_forest_median": sub["f_forest"].median()})
    print(pl.DataFrame(rows).sort(["aquifer", "canal"]))

    print("\n  forest quintiles (pooled) - raw medians to eyeball the shape:")
    print(df.drop_nulls("f_forest").with_columns(
        forest_q=pl.col("f_forest").qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"], allow_duplicates=True)
    ).group_by("forest_q").agg(n=pl.len(), f_forest=pl.col("f_forest").median(),
                               precip=pl.col("precip_mean").median(), dg_share=pl.col("dg_share").median(),
                               dg_mean=pl.col("dg_mean").median()).sort("forest_q"))

    print("\n[B] Has the relationship changed? Year-by-year partial Spearman(forest_share, delta_g/P | precipitation)")
    yr_rows = []
    for y in last10:
        sub = ann.filter(pl.col("year") == y).join(df.select(["mws_id", "aquifer", "canal"]), on="mws_id")
        r, p, n = partial_spearman(sub, "forest_share", "dg_over_p", ["precipitation"])
        r_hr, _, n_hr = partial_spearman(sub.filter(pl.col("aquifer") == "hard_rock"),
                                         "forest_share", "dg_over_p", ["precipitation"])
        yr_rows.append({"year": y, "n": n, "partial_r": r, "p": p, "partial_r_hard_rock": r_hr, "n_hard_rock": n_hr})
    yr = pl.DataFrame(yr_rows)
    print(yr)
    ok = yr.drop_nulls("partial_r").filter(pl.col("partial_r").is_not_nan())
    if ok.height >= 4:
        res = sps.linregress(ok["year"].to_numpy(), ok["partial_r"].to_numpy())
        print(f"  trend in the correlation: {res.slope:+.4f} per year (p={res.pvalue:.2g}, {ok.height} years)")
        e, l = ok.head(k)["partial_r"].mean(), ok.tail(k)["partial_r"].mean()
        print(f"  mean partial r early {early_y}: {e:+.3f}  late {late_y}: {l:+.3f}  difference {l - e:+.3f}")

    print("\n[C] Tree-cover change vs storage change (late - early delta_g), partial on precip_mean")
    for x in ["tree_slope_pp"] + (["net_tree_frac"] if "net_tree_frac" in df.columns else []):
        r, p, n = partial_spearman(df, x, "dg_change", ["precip_mean"])
        print(f"  {x:14s} ~ dg_change: r={r:+.3f} p={p:.2g} n={n}")

    print("\nReading: KG sign for e027 is unclear; a positive partial r favours the infiltration story, "
          "a negative one the transpiration story; only consistent signs across strata and years are meaningful.")


if __name__ == "__main__":
    main()
```
[A]: a positive partial r between f_forest and dg_share or dg_mean means MWS with more forest gain (or lose less) storage at the same rainfall. For soge_dev the sign is reversed, since a higher value means more stress.
Check whether the sign holds across the aquifer x canal strata. The KG gives e027 an unclear sign, so treat this as evidence, not a test.
[B]: a non-zero trend in the yearly partial r, or a clear early-vs-late difference, means the forest-storage association changed over the decade.
[C]: tests whether MWS that gained tree cover also improved their storage balance.
Recharge itself is never observed. All results use modelled storage-change proxies, which also reflect extraction.
