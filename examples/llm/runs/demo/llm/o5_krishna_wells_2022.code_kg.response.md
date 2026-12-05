```python
#!/usr/bin/env python3
"""
Krishna basin: wells dried unusually early in 2022 despite normal rainfall. What does CoRE Stack show?

KG-grounded reasoning
  - Well failure has NO indicator. It is read through its driver groundwater storage (e010, holds only in
    HARD ROCK; how_to_measure: dg_mean, dg_late_mean, dg_share, dg_neg_frac) and via over-extraction (e054).
  - Paths from rainfall (explain_link): e002 (+) -> recharge -> e088 (+) storage -> e010 (-) well failure.
    e088 is an ACCUMULATION edge: compare the year's flows with the CHANGE in storage, and remember the
    storage level entering 2022 is the sum of earlier years (antecedent deficit).
  - Rival causes that do not go through rainfall (find_confounders): extraction (e007; irr_share, cropping
    intensity via e006 where no canal) and ET (e009; et_p_ratio, where no canal).
  - Rainfall TIMING matters even when the total is normal: dry spells (dry_spell_mean, o004) and monsoon
    variability (e003, hard rock only).
  - Estimate within aquifer x canal classes, not pooled.
  Hypotheses checked, each per context:
    H0 rainfall really was normal (precip within +-20% of the MWS baseline);
    H1 antecedent storage deficit: delta_g negative over the preceding years;
    H2 the year's storage change was unusually negative despite normal rain (anomaly vs own baseline);
    H3 demand rose: ET / ET-P ratio and cropping intensity (non-kharif share) above baseline (e007, e008, e009);
    H4 poor rainfall distribution: more dry-spell weeks, low kharif share, late onset.

Assumptions: CoRE annual 'year' is the agricultural-year label. "Early in 2022" could fall in agricultural year
labelled 2021 (summer 2022 after monsoon 2021) or 2022 (monsoon 2022 onward); --years analyses both, default
2021 and 2022. Baseline = all earlier years. canal column 'canal_n' (uncertain). Well depth ('welldepth') is
reported if present but it is modelled, not farmer observation.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import AnomalyTsMethod


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Krishna")
    ap.add_argument("--years", nargs="+", type=int, default=[2021, 2022], help="agricultural-year labels to examine")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    st, an_res = view.static.df(), view.annual
    an = an_res.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g"], "annual")
    require(st, ["mws_id"], "static")
    notes = ["Well failure has no indicator in CoRE Stack/KG: it is inferred from modelled groundwater storage (delta_g).",
             "Groundwater recharge and market/policy pull are not measurable (no indicator)."]

    cc = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if all(c in an.columns for c in cc):
        irr = pl.col(cc[1]) + pl.col(cc[2]) + pl.col(cc[3])
        an = an.with_columns(irr_share=irr / (irr + pl.col(cc[0])))            # o017 extraction proxy
    else:
        notes.append("cropped-area columns missing: irr_share (extraction proxy) not computed.")
    an = an.with_columns(et_p=pl.col("et") / pl.col("precipitation"),
                         dr_ms=(pl.col("moderate") + pl.col("severe")) if {"moderate", "severe"} <= set(an.columns) else pl.lit(None))
    if "precipitation_kharif" in an.columns:
        an = an.with_columns(kharif_share=pl.col("precipitation_kharif") / pl.col("precipitation"))

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    soge_cls = pl.col("class_name") if "class_name" in st.columns else pl.lit(None, dtype=pl.Utf8)
    ctx = st.select(["mws_id"]).with_columns(
        aquifer=(pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
                 .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
                 .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")))
        if "aquifer_class" in st.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    if canal_col is None: notes.append("canal column missing: cannot separate e009 (no_canal) from e017 (canal).")
    if "aquifer_class" not in st.columns: notes.append("aquifer_class missing: e010 (hard rock only) cannot be isolated.")

    metrics = [c for c in ["precipitation", "et", "et_p", "delta_g", "irr_share", "cropping_intensity", "dry_spell",
                           "dr_ms", "kharif_share", "monsoon_onset", "welldepth"] if c in an.columns]

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20)
    all_years = sorted(an["year"].unique().drop_nulls().to_list())
    print("=" * 100)
    print(f"Basin {args.basin}: {an['mws_id'].n_unique()} MWS, years {all_years[0]}-{all_years[-1]}")
    for n in notes: print("NOTE:", n)

    print("\n[0] Basin median by year (context for the target years)")
    print(an.group_by("year").agg([pl.col(c).median() for c in metrics] + [(pl.col("delta_g") < 0).mean().alias("share_losing")])
          .sort("year"))

    for ty in args.years:
        if ty not in all_years:
            print(f"\nYear {ty} not in data; skipped."); continue
        base = an.filter(pl.col("year") < ty)
        if base["year"].n_unique() < 3:
            print(f"\nYear {ty}: fewer than 3 baseline years; skipped."); continue
        b = base.group_by("mws_id").agg(
            [pl.col(c).mean().alias(f"{c}_base") for c in metrics]
            + [pl.col(c).std().alias(f"{c}_sd") for c in ["delta_g", "et", "precipitation"]]
            + [pl.col("delta_g").sort_by("year").tail(3).sum().alias("dg_prev3_sum"),          # H1 antecedent
               (pl.col("delta_g") < 0).mean().alias("dg_neg_frac")]                           # o034
        )
        t = an.filter(pl.col("year") == ty).select(["mws_id"] + metrics)
        d = t.join(b, on="mws_id").join(ctx, on="mws_id", how="left").with_columns(
            rain_anom_pct=100 * (pl.col("precipitation") / pl.col("precipitation_base") - 1),
            dg_z=(pl.col("delta_g") - pl.col("delta_g_base")) / pl.col("delta_g_sd"),
            et_anom_pct=100 * (pl.col("et") / pl.col("et_base") - 1),
        ).with_columns(normal_rain=pl.col("rain_anom_pct").abs() <= 20)

        print("\n" + "=" * 100)
        print(f"TARGET agricultural year {ty} (baseline {all_years[0]}-{ty - 1})")
        print(f"H0 normal rainfall (+-20% of own baseline): {100 * d['normal_rain'].mean():.0f}% of MWS; "
              f"median anomaly {d['rain_anom_pct'].median():+.1f}%")
        nd = d.filter(pl.col("normal_rain"))
        print(f"Analysis restricted to the {nd.height} MWS with normal rainfall, by aquifer x canal "
              "(e010 holds in hard rock; e009 only where no canal):")
        agg = [pl.len().alias("n"),
               pl.col("rain_anom_pct").median().alias("rain_anom%"),
               (pl.col("dg_prev3_sum") < 0).mean().alias("H1_prior3y_deficit_share"),
               pl.col("dg_prev3_sum").median().alias("H1_prior3y_dg_mm"),
               pl.col("delta_g").median().alias("dg_mm"),
               pl.col("dg_z").median().alias("H2_dg_z"),
               (pl.col("dg_z") < -1).mean().alias("H2_share_dg_z<-1"),
               pl.col("et_anom_pct").median().alias("H3_et_anom%"),
               (pl.col("et_p") - pl.col("et_p_base")).median().alias("H3_d_et_p")]
        if "irr_share" in metrics:
            agg.append((pl.col("irr_share") - pl.col("irr_share_base")).median().alias("H3_d_irr_share"))
        if "cropping_intensity" in metrics:
            agg.append((pl.col("cropping_intensity") - pl.col("cropping_intensity_base")).median().alias("H3_d_ci"))
        if "dry_spell" in metrics:
            agg.append((pl.col("dry_spell") - pl.col("dry_spell_base")).median().alias("H4_d_dry_spell_wk"))
        if "kharif_share" in metrics:
            agg.append((pl.col("kharif_share") - pl.col("kharif_share_base")).median().alias("H4_d_kharif_share"))
        if "monsoon_onset" in metrics:
            agg.append((pl.col("monsoon_onset") - pl.col("monsoon_onset_base")).median().alias("H4_d_onset"))
        if "welldepth" in metrics:
            agg.append((pl.col("welldepth") - pl.col("welldepth_base")).median().alias("d_welldepth"))
        print(nd.group_by(["aquifer", "canal"]).agg(agg).sort(["aquifer", "canal"]))

        # Which explanation dominates among normal-rain MWS that lost storage abnormally?
        bad = nd.filter(pl.col("dg_z") < -1)
        if bad.height:
            flags = bad.with_columns(
                antecedent=pl.col("dg_prev3_sum") < 0,
                demand=(pl.col("et_anom_pct") > 10) | ((pl.col("irr_share") - pl.col("irr_share_base")) > 0.05
                                                       if "irr_share" in metrics else pl.lit(False)),
                timing=((pl.col("dry_spell") - pl.col("dry_spell_base")) >= 1) if "dry_spell" in metrics else pl.lit(False),
            )
            print(f"Among {bad.height} normal-rain MWS with abnormal storage loss (dg_z < -1), share showing each factor:")
            print(flags.group_by("aquifer").agg(n=pl.len(), antecedent_deficit=pl.col("antecedent").mean(),
                                                demand_rise=pl.col("demand").mean(), rain_timing=pl.col("timing").mean()))

        # Cross-check with the CoRE Lens anomaly detector (timeseries MAD against each MWS's own baseline)
        try:
            anom = an_res.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                                        baseline=(all_years[0], ty - 1), target_years=(ty, ty), threshold=2.0)
            ad = anom.df() if hasattr(anom, "df") else anom
            if "anomaly_score" in ad.columns:
                print(f"CoRE Lens MAD anomaly on delta_g in {ty}: median score {ad['anomaly_score'].median():.2f}; "
                      f"share |score|>2: {(ad['anomaly_score'].abs() > 2).mean():.2f}")
        except Exception as exc:
            print(f"(CoRE Lens anomaly check skipped: {exc})")

    print("\n[5] Within-season rainfall distribution (sub-annual), months of 2021-2022 vs climatology")
    try:
        sub = view.sub_annual.df()
        if {"sub_annual_date", "precipitation"} <= set(sub.columns):
            vals = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub.columns]
            s = sub.with_columns(dt=pl.col("sub_annual_date").cast(pl.Date)).with_columns(
                yr=pl.col("dt").dt.year(), mo=pl.col("dt").dt.month())
            clim = s.filter(pl.col("yr") < 2021).group_by("mo").agg([pl.col(v).median().alias(f"{v}_clim") for v in vals])
            recent = s.filter(pl.col("yr").is_in([2021, 2022])).group_by(["yr", "mo"]).agg([pl.col(v).median() for v in vals])
            print(recent.join(clim, on="mo").sort(["yr", "mo"]))
            print("  Normal annual totals can hide a monsoon that ended early or fell in a few heavy events "
                  "(more runoff, less recharge, e002); compare Sep-Nov rain and soil moisture with climatology.")
    except Exception as exc:
        print(f"  sub-annual data unavailable ({exc})")

    print("\nInterpretation guide: H1 (prior deficit) + normal rain => storage started low (accumulation, e088); "
          "H3 => extraction/ET outpaced recharge (e007/e009, no-canal MWS); H4 => rain timing cut recharge. "
          "Expect the clearest signal in hard rock (e010, e003).")


if __name__ == "__main__":
    main()
```
[0] gives the basin-wide yearly context. In each TARGET block, first check H0: did most MWS really get normal rainfall?
In the aquifer x canal table, H1_prior3y_dg_mm < 0 means storage entered the year already depleted. H2_dg_z < 0 means the year's storage change was worse than usual. H3 columns > 0 mean water demand (ET, irrigated share, cropping intensity) was higher than the baseline. H4 columns show changes in rainfall timing (more dry-spell weeks, later onset, a lower kharif share).
The flags table shows which explanation is most common among the normal-rain MWS that lost unusually much storage. Hard-rock rows matter most for well failure (e010).
Both 2021 and 2022 are analysed because the agricultural-year label for "early 2022" is ambiguous. Well failure itself is never observed; it is inferred from modelled storage.
