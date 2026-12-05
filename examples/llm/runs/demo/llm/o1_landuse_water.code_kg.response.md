```python
#!/usr/bin/env python3
"""
Exploratory analysis: land use change vs water availability in peninsular India (CoRE Stack via CoRE Lens).

KG framing (find_concepts / explain_link / enumerate_outcomes):
  Land use change concepts and indicators
    - deforestation: forest_to_farm_frac (o024), tcd_frac (o025)
    - urban_conversion: farm_to_built_frac (o027), urb_frac (o028), built_slope_pp (o029)
    - cropping_intensity: ci_mean (o020), double_slope_pp (o021), ci_slope (o022)
    - soil_health (sign -): degr_frac (o047), farm_to_barren_scrub_frac (o048)
    - tree_cover: f_forest (o042), net_tree_frac (o043), tree_slope_pp (o044)
  Water availability concepts and indicators
    - groundwater_storage: dg_mean (o031), dg_late_mean (o032), dg_share (o033), dg_neg_frac (o034, sign -)
    - surface_water_storage: swb_frac (o035), swb_rabi_persist (o036), swb_rabi_slope_pct (o037)
    - evapotranspiration: et_p_ratio (o040), et_slope (o041); stage of extraction soge_stage (o018, block level)
  Expected signs to check:
    H1 cropping intensity -> +extraction -> -groundwater storage (e006, e007), ONLY where canal = no_canal
    H2 cropping intensity -> +ET (e006 -> e008): ci vs et_p_ratio / et_slope positive
    H3 cropping intensity -> +stage of extraction (e090 via e006/e007): ci_mean vs soge_stage positive (block-level, coarse)
    H4 tree cover -> recharge -> storage (e027 unclear, e088 +): evidence only, no sign expected
  e007/e088 are ACCUMULATION edges: compare flows/drivers with the CHANGE of storage (dg trend, late-early),
  not with its level. All context-bound edges are tested within the context class.
  Rainfall (e002) confounds everything: partial correlations control for rain_norm.

Assumptions: peninsular India = states in --states; lulc/static areas in ha; terrain areas in % of MWS;
canal column 'canal_n' (uncertain); irr_share proxy = non-kharif cropped share of cropped area.
NOT measurable (no KG indicator): groundwater recharge, farmland abandonment (only a derived rule),
drinking-water conditions. They are not substituted.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as sps

from core_lens import AoI
from core_lens.entities import MWSEntity

PENINSULAR = ["Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh", "Tamil Nadu", "Kerala", "Goa", "Odisha"]


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def has(df, *cols):
    return all(c in df.columns for c in cols)


def slope_expr(y):
    xc = pl.col("year") - pl.col("year").mean()
    return (xc * (y - y.mean())).sum() / (xc * xc).sum()


def pspear(d, x, y, controls=()):
    d = d.select([x, y, *controls]).drop_nulls()
    d = d.filter(pl.all_horizontal([pl.col(c).is_finite() for c in d.columns]))
    n = d.height
    if n < 20:
        return np.nan, np.nan, n
    rx, ry = sps.rankdata(d[x]), sps.rankdata(d[y])
    if controls:
        Z = np.column_stack([np.ones(n)] + [sps.rankdata(d[c]) for c in controls])
        rx = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
        ry = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    r = np.corrcoef(rx, ry)[0, 1]
    dof = n - 2 - len(controls)
    p = 2 * sps.t.sf(abs(r * np.sqrt(dof / max(1e-12, 1 - r * r))), dof)
    return r, p, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=PENINSULAR)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, state=args.states).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g", "cropping_intensity", "tree_forest_area"], "annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], "static")
    skipped = []

    years = sorted(an["year"].unique().drop_nulls().to_list())
    k = 3
    early, late = years[:k], years[-k:]
    an = an.join(st.select(["mws_id", "area_ha"]), on="mws_id", how="left")

    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),
        pl.col("delta_g").mean().alias("dg_mean"),                                                   # o031
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),               # o033
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),                                         # o034
        pl.col("delta_g").filter(pl.col("year").is_in(late)).mean().alias("dg_late_mean"),           # o032
        (pl.col("delta_g").filter(pl.col("year").is_in(late)).mean()
         - pl.col("delta_g").filter(pl.col("year").is_in(early)).mean()).alias("dg_change"),
        slope_expr(pl.col("delta_g")).alias("dg_slope"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),                    # o040
        slope_expr(pl.col("et")).alias("et_slope"),                                                  # o041
        pl.col("cropping_intensity").mean().alias("ci_mean"),                                        # o020
        slope_expr(pl.col("cropping_intensity")).alias("ci_slope"),                                  # o022
        (pl.col("tree_forest_area") / pl.col("area_ha")).mean().alias("f_forest"),                   # o042
        (100 * slope_expr(pl.col("tree_forest_area") / pl.col("area_ha"))).alias("tree_slope_pp"),   # o044
    ]
    if has(an, "doubly_cropped_area"):
        aggs.append((100 * slope_expr(pl.col("doubly_cropped_area") / pl.col("area_ha"))).alias("double_slope_pp"))  # o021
    if has(an, "built_up_area"):
        aggs.append((100 * slope_expr(pl.col("built_up_area") / pl.col("area_ha"))).alias("built_slope_pp"))  # o029
    else:
        skipped.append("built_slope_pp (built_up_area missing)")
    crop_cols = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if has(an, *crop_cols):
        irr = pl.col("single_non_kharif_cropped_area") + pl.col("doubly_cropped_area") + pl.col("triply_cropped_area")
        crop = irr + pl.col("single_kharif_cropped_area")
        aggs.append((irr / crop).mean().alias("irr_share"))                                         # o017 (extraction proxy)
    else:
        skipped.append("irr_share (cropped-area columns missing)")
    if has(an, "total_area", "rabi_area", "kharif_area"):
        aggs += [(pl.col("total_area") / pl.col("area_ha")).mean().alias("swb_frac"),               # o035
                 (pl.col("rabi_area") / pl.col("kharif_area")).mean().alias("swb_rabi_persist"),     # o036
                 (100 * slope_expr(pl.col("rabi_area")) / pl.col("rabi_area").mean()).alias("swb_rabi_slope_pct")]  # o037
    else:
        skipped.append("surface water indicators (swb columns missing)")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "state", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev",
                        "hill_slope_area", "ridge_area", "plain_area", canal_col, "forest_to_farm_area",
                        "total_tree_cover_decrease_area", "total_tree_cover_increase_area", "tree_farm_to_built_up_area",
                        "total_urbanization_area", "total_degradation_area", "farm_to_barren_area",
                        "farm_to_scrub_land_area"] if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")
    A = pl.col("area_ha")
    derived = {
        "forest_to_farm_frac": ("forest_to_farm_area",), "tcd_frac": ("total_tree_cover_decrease_area",),
        "farm_to_built_frac": ("tree_farm_to_built_up_area",), "urb_frac": ("total_urbanization_area",),
        "degr_frac": ("total_degradation_area",),
    }
    for name, (src,) in derived.items():
        if src in df.columns:
            df = df.with_columns((pl.col(src) / A).alias(name))
        else:
            skipped.append(f"{name} ({src} missing)")
    if has(df, "farm_to_barren_area", "farm_to_scrub_land_area"):
        df = df.with_columns(((pl.col("farm_to_barren_area") + pl.col("farm_to_scrub_land_area")) / A)
                             .alias("farm_to_barren_scrub_frac"))                                    # o048
    if has(df, "total_tree_cover_increase_area", "total_tree_cover_decrease_area"):
        df = df.with_columns(((pl.col("total_tree_cover_increase_area") - pl.col("total_tree_cover_decrease_area")) / A)
                             .alias("net_tree_frac"))                                                # o043
    df = df.with_columns(rain_norm=pl.col("precip_mean") * pl.col("rain_factor"))                   # o002
    soge = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        aquifer=pl.when(soge.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    if has(df, "hill_slope_area", "ridge_area", "plain_area"):
        fh = (pl.col("hill_slope_area") + pl.col("ridge_area")) / 100
        df = df.with_columns(terrain=pl.when(fh >= 0.25).then(pl.lit("hilly"))
                             .when(pl.col("plain_area") / 100 < 0.6).then(pl.lit("undulating")).otherwise(pl.lit("plain")))
    else:
        df = df.with_columns(terrain=pl.lit("unknown")); skipped.append("terrain context")
    if canal_col is None:
        skipped.append("canal context (H1 cannot be restricted to no_canal)")

    pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20)
    print("=" * 95)
    print(f"Peninsular India ({', '.join(args.states)}): {df.height} MWS, years {years[0]}-{years[-1]}; "
          f"early {early} vs late {late}")
    for s in skipped:
        print("SKIPPED/MISSING:", s)
    print("NOT MEASURABLE: groundwater recharge (no indicator; only via storage, e088), farmland abandonment "
          "(derived rule only), drinking-water conditions. Not substituted.")

    luc = [c for c in ["ci_mean", "ci_slope", "double_slope_pp", "irr_share", "f_forest", "tree_slope_pp", "net_tree_frac",
                       "forest_to_farm_frac", "tcd_frac", "urb_frac", "farm_to_built_frac", "built_slope_pp",
                       "degr_frac", "farm_to_barren_scrub_frac"] if c in df.columns]
    water = [c for c in ["dg_mean", "dg_share", "dg_change", "dg_slope", "dg_neg_frac", "et_p_ratio", "et_slope",
                         "swb_frac", "swb_rabi_persist", "swb_rabi_slope_pct", "soge_dev"] if c in df.columns]

    print("\n[1] Descriptive statistics")
    print(df.select(luc + water + ["rain_norm"]).describe())
    print("\n[2] Context mix")
    for c in ["state", "rainfall", "aquifer", "terrain", "canal"]:
        if c in df.columns:
            print(f"  {c}:", dict(df.group_by(c).len().sort("len", descending=True).iter_rows()))

    print("\n[3] Land-use change x water indicators: partial Spearman controlling rain_norm (pooled)")
    rows = []
    for x in luc:
        for y in water:
            r, p, n = pspear(df, x, y, ["rain_norm"])
            rows.append({"land_use": x, "water": y, "r": r, "p": p, "n": n})
    mat = pl.DataFrame(rows)
    print(mat.pivot(on="water", index="land_use", values="r").with_columns(pl.selectors.numeric().round(2)))
    print("  strongest pairs (|r|, p<0.01):")
    print(mat.filter(pl.col("p") < 0.01).with_columns(absr=pl.col("r").abs()).sort("absr", descending=True).head(15))

    print("\n[4] KG hypotheses, tested in the contexts where the edges hold (partial on rain_norm)")
    tests = [
        ("H1 e006>e007 ci_mean -> dg_change (accumulation: use CHANGE)", "ci_mean", "dg_change", "-", "canal", "no_canal"),
        ("H1 e006>e007 ci_slope -> dg_slope", "ci_slope", "dg_slope", "-", "canal", "no_canal"),
        ("H1 contrast: canal_present (edge not expected)", "ci_mean", "dg_change", "~0", "canal", "canal_present"),
        ("H2 e006>e008 ci_mean -> et_p_ratio", "ci_mean", "et_p_ratio", "+", None, None),
        ("H2 e008 ci_slope -> et_slope", "ci_slope", "et_slope", "+", None, None),
        ("H3 e090 ci_mean -> soge_dev (block level)", "ci_mean", "soge_dev", "+", None, None),
        ("H4 e027>e088 f_forest -> dg_change (sign unclear)", "f_forest", "dg_change", "?", None, None),
        ("H4 e027>e088 tree_slope_pp -> dg_slope (sign unclear)", "tree_slope_pp", "dg_slope", "?", None, None),
    ]
    for label, x, y, exp, dim, cls in tests:
        if x not in df.columns or y not in df.columns:
            print(f"  {label}: skipped (missing {x} or {y})"); continue
        sub = df.filter(pl.col(dim) == cls) if dim else df
        r, p, n = pspear(sub, x, y, ["rain_norm"])
        ok = ("consistent" if (exp == "+" and r > 0 and p < 0.05) or (exp == "-" and r < 0 and p < 0.05)
              else "not supported" if exp in "+-" else "evidence only")
        print(f"  {label:58s} [{cls or 'all'}] r={r:+.3f} p={p:.2g} n={n} expect {exp}: {ok}")
    if "aquifer" in df.columns:
        print("  H1 by aquifer within no_canal (hard rock should respond faster):")
        for aq in ["hard_rock", "alluvium"]:
            r, p, n = pspear(df.filter((pl.col("canal") == "no_canal") & (pl.col("aquifer") == aq)),
                             "ci_mean", "dg_change", ["rain_norm"])
            print(f"    {aq:10s} r={r:+.3f} p={p:.2g} n={n}")

    print("\n[5] Stratified view: median water indicators by cropping-intensity tercile and canal class")
    print(df.drop_nulls("ci_mean").with_columns(
        ci_tercile=pl.col("ci_mean").qcut(3, labels=["low", "mid", "high"], allow_duplicates=True)
    ).group_by(["canal", "ci_tercile"]).agg(
        [pl.len().alias("n")] + [pl.col(c).median() for c in ["dg_share", "dg_change", "et_p_ratio"] + (["soge_dev"] if "soge_dev" in df.columns else [])]
    ).sort(["canal", "ci_tercile"]))

    print("\n[6] By rainfall regime x terrain: medians of land-use change and storage change")
    print(df.group_by(["rainfall", "terrain"]).agg(
        [pl.len().alias("n")] + [pl.col(c).median() for c in ["ci_slope", "tree_slope_pp", "dg_change", "et_slope"]]
        + ([pl.col("urb_frac").median()] if "urb_frac" in df.columns else [])
    ).sort(["rainfall", "terrain"]))

    print("\n[7] Did land use and storage shift together over time? Paired early vs late window (Wilcoxon)")
    w = an.filter(pl.col("year").is_in(early + late)).with_columns(
        period=pl.when(pl.col("year").is_in(late)).then(pl.lit("late")).otherwise(pl.lit("early"))
    ).group_by(["mws_id", "period"]).agg(ci=pl.col("cropping_intensity").mean(), dg=pl.col("delta_g").mean(),
                                          et=pl.col("et").mean(), p=pl.col("precipitation").mean())
    wide = w.pivot(on="period", index="mws_id", values=["ci", "dg", "et", "p"]).drop_nulls()
    for v in ["ci", "et", "dg", "p"]:
        a, b = wide[f"{v}_early"].to_numpy(), wide[f"{v}_late"].to_numpy()
        stat, p = sps.wilcoxon(a, b) if len(a) > 10 else (np.nan, np.nan)
        print(f"  {v:3s}: median early {np.median(a):9.3f} late {np.median(b):9.3f}  p={p:.2g}")


if __name__ == "__main__":
    main()
```
Section [3] is an exploratory map of how each land-use change indicator moves with each water indicator, net of rainfall. Read it together with [4], where the edges are tested only in the contexts where they hold.
In [4], H1 (cropping intensity lowering storage through e006 and e007) should come out negative only in no_canal MWS, and most strongly in hard rock. H2 and H3 should be positive. H4 (tree cover) is evidence only, because the KG gives e027 an unclear sign.
Storage is always compared through its change (dg_change, dg_slope), as the accumulation edges require.
[5]–[6] show the same patterns as medians by tercile and context, so they can be checked by eye. [7] shows whether cropping intensity, ET and storage shifted between the early and late windows, with rainfall given alongside as the confounder.
Groundwater recharge and farmland abandonment have no indicator, so they are reported as not measurable rather than substituted.
