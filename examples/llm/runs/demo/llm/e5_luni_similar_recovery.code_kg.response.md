```python
#!/usr/bin/env python3
"""
Luni basin restoration: find micro-watersheds (MWS) in OTHER basins that look like Luni MWS in terrain and
hydrology but whose groundwater storage has recovered, and show what interventions they had.

KG-grounded design:
  - Groundwater storage (outcome) is observed through dg_mean (o031), dg_late_mean (o032), dg_share (o033),
    dg_neg_frac (o034, sign -). Caveat from the KG: modelled delta_g is biased negative (CS-67), so use
    POOLED PERCENTILES, not absolute zero, to call "recovery".
  - Its causes (enumerate_causes): extraction (e007 -, via irr_share / ci_mean, e006 only where no_canal),
    ET (e009 -, only where no_canal; et_p_ratio), recharge (e088 +; NOT measurable), rainfall (e002 +),
    monsoon variability (e003 -, only hard rock), canal seepage (e015, NOT measurable), tree cover (e027, unclear).
  - So "similar" = same contexts (terrain, aquifer, rainfall regime, canal) + close on hydrological drivers
    (rain_norm, precip_cv, runoff_ratio, et_p_ratio, f_hill, f_plain).
  - "Recovered" = late-window storage change better than early window, in the top pooled percentiles, and
    NOT explained by a wetter late window alone (rainfall is a confounder via e002).
  - Interventions: NREGA soil & water conservation / irrigation / land restoration / plantation works and
    restoration areas are reported as descriptive leads, not proven causes.

Assumptions: candidate pool = the states given by --states (default: dry and semi-arid states around Luni);
terrain area columns are percentages of the MWS (f_hill = (hill_slope_area+ridge_area)/100 as in the KG);
canal column 'canal_n' (uncertain). System gate sys_gw_users needs irrigation-source shares: skipped.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity

FEATURES = ["rain_norm", "precip_cv", "runoff_ratio", "et_p_ratio", "f_hill", "f_plain"]
NREGA = ["soil_and_water_conservation", "irrigation_on_farms", "land_restoration", "plantations"]
DEFAULT_STATES = ["Rajasthan", "Gujarat", "Madhya Pradesh", "Maharashtra", "Karnataka",
                  "Telangana", "Andhra Pradesh", "Tamil Nadu", "Haryana"]


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def build(view, label, k_window=3):
    static, annual = view.static.df(), view.annual.df()
    require(annual, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], f"{label} annual")
    require(static, ["mws_id", "basin_name", "area_ha", "rain_factor", "hill_slope_area", "ridge_area", "plain_area",
                     "aquifer_class"],
            f"{label} static")
    years = sorted(annual["year"].unique().drop_nulls().to_list())
    early, late = years[:k_window], years[-k_window:]
    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),                                # o001
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),  # o003
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),            # o040
        pl.col("delta_g").mean().alias("dg_mean"),                                           # o031
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),       # o033
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),                                 # o034
        pl.col("delta_g").filter(pl.col("year").is_in(early)).mean().alias("dg_early"),
        pl.col("delta_g").filter(pl.col("year").is_in(late)).mean().alias("dg_late_mean"),   # o032
        pl.col("precipitation").filter(pl.col("year").is_in(early)).mean().alias("p_early"),
        pl.col("precipitation").filter(pl.col("year").is_in(late)).mean().alias("p_late"),
        ((xc * (pl.col("delta_g") - pl.col("delta_g").mean())).sum() / (xc * xc).sum()).alias("dg_slope"),
    ]
    if "cropping_intensity" in annual.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))                    # o020
    for c in NREGA:
        if c in annual.columns:
            aggs.append(pl.col(c).fill_null(0).sum().alias(f"nrega_{c}"))
    per = annual.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in static.columns), None)
    keep = ["mws_id", "basin_name", "state", "district", "area_ha", "rain_factor", "hill_slope_area", "ridge_area",
            "plain_area", "aquifer_class", "class_name", "soge_dev", "n_upstream", canal_col,
            "mosaic_restoration_area", "protection_area", "wide_scale_restoration_area"]
    keep = [c for c in dict.fromkeys(keep) if c and c in static.columns]
    df = per.join(static.select(keep), on="mws_id", how="left").with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),                             # o002
        f_hill=(pl.col("hill_slope_area") + pl.col("ridge_area")) / 100,
        f_plain=pl.col("plain_area") / 100,
        dg_change=pl.col("dg_late_mean") - pl.col("dg_early"),
        p_change_pct=100 * (pl.col("p_late") - pl.col("p_early")) / pl.col("p_early"),
    )
    soge = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        aquifer=pl.when(soge.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")),
        terrain=pl.when(pl.col("f_hill") >= 0.25).then(pl.lit("hilly"))
        .when(pl.col("f_plain") < 0.6).then(pl.lit("undulating")).otherwise(pl.lit("plain")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    nrega_cols = [f"nrega_{c}" for c in NREGA if f"nrega_{c}" in df.columns]
    if nrega_cols:
        df = df.with_columns(nrega_water_works_per_1000ha=pl.sum_horizontal(
            [pl.col(c) for c in nrega_cols if c.endswith(("conservation", "farms"))]) / (pl.col("area_ha") / 1000))
    return df, years, early, late, canal_col


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--target-basin", default="Luni")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES, help="where to search for analogues")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    luni, yrs_l, *_ = build(AoI(args.data, basin_name=args.target_basin).mws, "target")
    pool, yrs, early, late, canal_col = build(AoI(args.data, state=args.states).mws, "pool")
    pool = pool.filter(pl.col("basin_name") != args.target_basin)
    if luni.height == 0:
        sys.exit(f"No MWS found for basin {args.target_basin}")

    # ---- Luni profile: dominant context classes + median drivers ----
    dom = {c: luni[c].drop_nulls().mode().to_list()[0] for c in ["terrain", "aquifer", "rainfall", "canal"]}
    prof = {f: luni[f].median() for f in FEATURES}
    print("=" * 95)
    print(f"Target {args.target_basin}: {luni.height} MWS, years {yrs_l[0]}-{yrs_l[-1]}")
    print("Context mix in Luni:")
    for c in ["terrain", "aquifer", "rainfall", "canal"]:
        print("  ", c, dict(luni.group_by(c).len().sort("len", descending=True).iter_rows()))
    print("Luni median drivers:", {k: round(v, 3) if v is not None else None for k, v in prof.items()})
    print(f"Luni storage: median dg_share={luni['dg_share'].median():.3f}, dg_neg_frac={luni['dg_neg_frac'].median():.2f}, "
          f"median dg_change={luni['dg_change'].median():.1f} mm/yr")

    # ---- 1) same contexts (edges e003/e006/e009/e015 are context-bound, so analogues must share them) ----
    cand = pool.filter((pl.col("aquifer") == dom["aquifer"]) & (pl.col("rainfall") == dom["rainfall"])
                       & (pl.col("terrain") == dom["terrain"]))
    if canal_col and dom["canal"] != "unknown":
        cand = cand.filter(pl.col("canal") == dom["canal"])
    print(f"\nCandidates in other basins sharing Luni's dominant contexts {dom}: {cand.height} of {pool.height}")
    if cand.height < 20:
        print("  few exact-context matches; relaxing terrain (keeping aquifer and rainfall, which gate e003/e002)")
        cand = pool.filter((pl.col("aquifer") == dom["aquifer"]) & (pl.col("rainfall") == dom["rainfall"]))

    # ---- 2) similarity on hydrological drivers: z-scores from the pool, Euclidean distance to Luni profile ----
    cand = cand.drop_nulls(FEATURES)
    z = [((pl.col(f) - prof[f]) / pool[f].std()) ** 2 for f in FEATURES]
    cand = cand.with_columns(distance=pl.sum_horizontal(z).sqrt()).with_columns(
        similarity_pct=100 * (1 - pl.col("distance").rank() / pl.len()))
    similar = cand.filter(pl.col("distance") <= cand["distance"].quantile(0.25))   # closest quarter

    # ---- 3) recovery, judged with POOLED percentiles because delta_g is biased negative (CS-67) ----
    pool_q = pool["dg_change"].quantile(0.75)
    similar = similar.with_columns(
        dg_change_pctile=pl.col("dg_change").rank() / pl.len(),
        rain_explained=(pl.col("p_change_pct") > 10),   # late window >10% wetter: recovery may be rain (e002)
    )
    recovered = similar.filter((pl.col("dg_change") >= pool_q) & (pl.col("dg_slope") > 0))
    print(f"\nSimilar MWS (closest 25% on {FEATURES}): {similar.height}")
    print(f"Recovered = dg_change (mean delta_g {late} minus {early}) >= pool 75th pct ({pool_q:.1f} mm/yr) "
          f"and positive delta_g trend: {recovered.height}")
    print(f"  of which late window was >10% wetter (recovery may be rainfall, e002): "
          f"{recovered.filter(pl.col('rain_explained')).height}")

    show = [c for c in ["mws_id", "basin_name", "state", "district", "distance", "dg_early", "dg_late_mean",
                        "dg_change", "p_change_pct", "dg_neg_frac", "et_p_ratio", "runoff_ratio", "ci_mean",
                        "soge_dev", "nrega_water_works_per_1000ha", "nrega_land_restoration", "nrega_plantations",
                        "wide_scale_restoration_area", "mosaic_restoration_area", "protection_area"]
            if c in recovered.columns]
    pl.Config.set_tbl_rows(args.top + 5); pl.Config.set_tbl_cols(len(show))
    print(f"\nTop {args.top} analogues (not rain-explained first, then most similar):")
    print(recovered.sort(["rain_explained", "distance"]).select(show).head(args.top))

    # ---- 4) what distinguishes recovered analogues from non-recovered similar ones (leads, not proof) ----
    print("\nRecovered vs non-recovered similar MWS (medians) - candidate levers:")
    comp = [c for c in ["et_p_ratio", "ci_mean", "runoff_ratio", "p_change_pct", "soge_dev",
                        "nrega_water_works_per_1000ha", "nrega_land_restoration", "nrega_plantations"]
            if c in similar.columns]
    print(similar.with_columns(recovered=pl.col("mws_id").is_in(recovered["mws_id"].implode()))
          .group_by("recovered").agg([pl.len().alias("n")] + [pl.col(c).median() for c in comp]))
    print("KG expectation: lower et_p_ratio / ci_mean (less extraction, e006/e007/e009) should go with recovery.")
    print("\nNOT MEASURABLE: groundwater recharge, canal seepage, market/policy pull (no KG indicator). "
          "Waterbody storage and actual intervention siting are not observed; NREGA counts are leads only. "
          "System gate sys_gw_users skipped (no irrigation-source shares).")


if __name__ == "__main__":
    main()
```
The first block profiles Luni: its dominant terrain, aquifer, rainfall and canal classes and its median hydrological drivers. Analogues must share those contexts.
distance is a z-scored Euclidean distance to the Luni profile (lower is more similar). dg_change is late-window minus early-window mean delta_g in mm/yr.
Recovery is judged against the pool's 75th percentile, not against zero, because modelled delta_g is biased negative (CS-67).
Rows with rain_explained = true had a late window more than 10% wetter, so their recovery may just be rainfall (e002). Learn from the rows marked false.
The last table compares recovered with non-recovered analogues. Differences in NREGA works, ET/P or cropping intensity are leads to investigate, not proven intervention effects.
