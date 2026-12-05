```python
#!/usr/bin/env python3
"""
Nashik district: which 50 micro-watersheds (MWS) should get groundwater-recharge funding, and which 10 most
urgently need water-conservation intervention? CoRE Stack via CoRE Lens.

KG-grounded selection logic
  A. Recharge OPPORTUNITY (groundwater.recharge_opportunity, ungrounded rule; edges e003, e010, e035, e089):
       holds when hard-rock aquifer AND runoff available (runoff_ratio >= 0.2, severe 0.3) AND block stage of
       extraction high (soge_stage >= 70, severe 100). Intensity = 100*min(s_runoff, s_soge)*(0.8+0.2*headwater).
       Rationale: in hard rock storage cannot carry over between years (e003), and falling storage dries wells
       (e010), so capturing runoff locally pays off most there.
  B. NEED (stress):
       groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092): soge_stage, dg_share LOW
         (pooled 25th/10th pct, limited -0.1/-0.2), dg_neg_frac HIGH (pooled 75th/90th pct), with contexts.
       groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio >= 1.0 (1.15 with canal).
  Funding 50 for RECHARGE: rank first by opportunity (A), then by need (B); recharge structures only make
       sense where there is runoff to capture, so need alone does not qualify an MWS.
  Top 10 URGENT for water conservation: rank by need (B), the most stressed regardless of runoff.
  Tie-breaks at MWS level because soge_stage is a BLOCK value: dg_share (more negative first), runoff_ratio.
  Not measurable: groundwater recharge itself and canal seepage (no indicator). System gate sys_gw_users needs
  irrigation-source shares that CoRE Stack lacks: skipped.

Assumptions: canal/river columns 'canal_n'/'river_n' (uncertain); terrain areas in % of MWS.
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
    ap.add_argument("--district", default="Nashik")
    ap.add_argument("--n-fund", type=int, default=50)
    ap.add_argument("--n-urgent", type=int, default=10)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], "annual")
    require(st, ["mws_id", "area_ha", "aquifer_class", "soge_dev"], "static")
    notes = ["sys_gw_users gate skipped (irrigation-source shares not in CoRE Stack).",
             "Groundwater recharge and canal seepage have no indicator: recharge potential is inferred from runoff, "
             "not measured.", "soge_stage is assessed per block: MWS in one block share it."]

    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        pl.col("runoff").mean().alias("runoff_mm"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        ((xc * (pl.col("delta_g") - pl.col("delta_g").mean())).sum() / (xc * xc).sum()).alias("dg_slope"),
    ]
    if "cropping_intensity" in an.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))
    else:
        notes.append("cropping_intensity missing: ctx_high_ci not used.")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "tehsil", "area_ha", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        "hill_slope_area", "ridge_area", "plain_area", "rain_factor", canal_col, river_col]
            if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")
    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")),
        headwater=(pl.col("n_upstream") == 0).fill_null(False) if "n_upstream" in df.columns else pl.lit(False),
        no_canal=(pl.col(canal_col) == 0) if canal_col else pl.lit(True),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(False),
    )
    if "n_upstream" not in df.columns: notes.append("n_upstream missing: headwater bonus not applied.")
    if canal_col is None: notes.append("canal column missing: treated as no canal ('always' ET thresholds).")
    if river_col is None: notes.append("river column missing: ctx_no_river treated as false.")
    if {"hill_slope_area", "ridge_area", "plain_area"} <= set(df.columns):
        fh, fp = (pl.col("hill_slope_area") + pl.col("ridge_area")) / 100, pl.col("plain_area") / 100
        df = df.with_columns(terrain=pl.when(fh >= 0.25).then(pl.lit("hilly")).when(fp < 0.6).then(pl.lit("undulating"))
                             .otherwise(pl.lit("plain")))

    gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
    n_fire = df["dg_neg_frac"].quantile(0.75)
    n_sev = max(df["dg_neg_frac"].quantile(0.90), n_fire + 1e-6)
    canal_present = ~pl.col("no_canal")
    df = df.with_columns(
        s_runoff=grade(pl.col("runoff_ratio"), 0.2, 0.3),
        s_soge=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg=grade(pl.col("dg_neg_frac"), n_fire, n_sev),
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.3).otherwise(1.15)),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        hard=(pl.col("aquifer") == "hard_rock"),
    )
    hw = pl.col("headwater").cast(pl.Float64)
    pos = lambda c: pl.col(c) > 0
    opp = pl.col("hard") & pos("s_runoff") & pos("s_soge")
    over = ((pos("s_soge") & (pl.col("hard") | pos("ctx_high_ci") | pl.col("headwater")
                               | (pl.col("no_canal") & pl.col("no_river")) | pos("s_gw_deficit") | pos("s_dg_neg")))
            | (pos("s_gw_deficit") & pos("s_dg_neg")))
    df = df.with_columns(
        recharge_opp=opp,
        opp_int=pl.when(opp).then(100 * pl.min_horizontal("s_runoff", "s_soge") * (0.8 + 0.2 * hw)).otherwise(0.0),
        over_extraction=over,
        over_int=pl.when(over).then(100 * pl.max_horizontal(pl.col("s_soge"), pl.min_horizontal("s_gw_deficit", "s_dg_neg"))
                                    * (0.75 + 0.25 * pl.max_horizontal(pl.col("hard").cast(pl.Float64), pl.col("ctx_high_ci"), hw))
                                    ).otherwise(0.0),
        wb_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * pl.col("no_canal").cast(pl.Float64)),
    ).with_columns(need=pl.max_horizontal("over_int", "wb_int"))

    def reason(row):
        r = []
        if row["recharge_opp"]: r.append(f"recharge opportunity {row['opp_int']:.0f} (runoff {row['runoff_ratio']:.2f}, hard rock, soge {row['soge_dev']:.0f}%)")
        if row["over_extraction"]: r.append(f"over-extraction {row['over_int']:.0f}")
        if row["wb_int"] > 0: r.append(f"ET/P {row['et_p_ratio']:.2f}")
        if row["dg_share"] is not None and row["dg_share"] <= gw_fire: r.append(f"dg_share {row['dg_share']:.2f}")
        if row["headwater"]: r.append("headwater")
        return "; ".join(r) or "below thresholds (filled by rank)"

    pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(14); pl.Config.set_fmt_str_lengths(110)
    print("=" * 100)
    print(f"District {args.district}: {df.height} MWS, years {df['y0'].min()}-{df['y1'].max()}")
    for n in notes: print("NOTE:", n)
    print(f"Thresholds: runoff_ratio 0.2/0.3; soge_stage 70/100; dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); "
          f"dg_neg_frac >= {n_fire:.2f} (severe {n_sev:.2f}); ET/P 1.0/1.15 (1.15/1.3 with canal)")
    print("Counts:", {"hard_rock": df.filter("hard").height, "recharge_opportunity": df.filter("recharge_opp").height,
                      "over_extraction": df.filter("over_extraction").height,
                      "ET>P": df.filter(pl.col("wb_int") > 0).height})
    if "tehsil" in df.columns:
        print(df.group_by("tehsil").agg(n=pl.len(), soge=pl.col("soge_dev").first(), opp=pl.col("recharge_opp").sum(),
                                        over=pl.col("over_extraction").sum(), med_dg_share=pl.col("dg_share").median())
              .sort("opp", descending=True))

    cols = [c for c in ["rank", "mws_id", "tehsil", "terrain", "opp_int", "need", "runoff_ratio", "soge_dev", "dg_share",
                        "dg_neg_frac", "et_p_ratio", "headwater", "why"] if c in df.columns or c in ("rank", "why")]

    # ---- 50 for recharge funding: opportunity first, then need, then MWS-level tie-breaks ----
    fund = df.sort(["recharge_opp", "opp_int", "need", "dg_share", "runoff_ratio"],
                   descending=[True, True, True, False, True], nulls_last=True).head(args.n_fund)
    fund = fund.with_columns(rank=pl.int_range(1, pl.len() + 1),
                             why=pl.struct(pl.all()).map_elements(reason, return_dtype=pl.Utf8))
    n_opp = fund.filter("recharge_opp").height
    print(f"\n[A] {args.n_fund} MWS recommended for recharge interventions ({n_opp} meet the KG recharge-opportunity rule"
          + (f"; the other {args.n_fund - n_opp} are filled by need and runoff and should be checked on the ground)" if n_opp < args.n_fund else ")"))
    print(fund.select(cols))

    # ---- top 10 urgent for water conservation: need first ----
    urg = df.sort(["need", "dg_share", "dg_neg_frac"], descending=[True, False, True], nulls_last=True).head(args.n_urgent)
    urg = urg.with_columns(rank=pl.int_range(1, pl.len() + 1),
                           why=pl.struct(pl.all()).map_elements(reason, return_dtype=pl.Utf8))
    print(f"\n[B] Top {args.n_urgent} most urgent for water-conservation intervention (by stress intensity)")
    print(urg.select(cols))
    both = set(fund["mws_id"]) & set(urg["mws_id"])
    print(f"\n{len(both)} of the top {args.n_urgent} urgent MWS are also in the recharge list; the rest need demand "
          f"management (crop-water budgeting, e007/e009) more than recharge structures, e.g. little runoff to capture.")


if __name__ == "__main__":
    main()
```
[A] is the funding list. MWS that meet the KG recharge-opportunity rule (hard rock, runoff_ratio of at least 0.2, block extraction stage of at least 70%) come first and are ordered by intensity (0–100). Rows marked "filled by rank" do not meet the rule.
[B] ranks MWS by stress (the stronger of over-extraction and ET>P). These are the most urgent cases even where there is little runoff to harvest.
The `why` column gives each MWS's justification in numbers. Check that runoff_ratio, soge_dev and dg_share support it.
soge_stage is a block value, so ties within a block are broken by the MWS-level dg_share and runoff_ratio.
Recharge itself is not measured; the potential is inferred from runoff, and ground truthing is still needed.
