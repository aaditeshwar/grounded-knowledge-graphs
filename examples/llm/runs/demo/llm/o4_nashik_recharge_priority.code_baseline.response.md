```python
"""
Nashik district: which 50 micro-watersheds (MWS) should get groundwater recharge funding, and which 10 are
most urgent? Transparent, multi-criteria ranking from CoRE Stack data via CoRE Lens.

Logic: a recharge intervention is most useful where (a) groundwater is under stress (NEED) and
(b) recharge structures can work and matter (SUITABILITY / IMPACT).

NEED (weights sum to 0.70)
  gw_trend      0.25  OLS slope of welldepth over all years (mm/yr); more negative = worse
  dG_mean       0.15  mean annual delta_g (mm/yr); more negative = worse
  deficit_share 0.10  share of years with delta_g < 0
  soge_dev      0.10  stage of groundwater extraction (%); higher = worse
  drought_weeks 0.10  mean weeks of moderate+severe drought per year
SUITABILITY / IMPACT (0.30)
  runoff_ratio  0.10  runoff / precipitation: water available to harvest
  plain_slopy   0.05  share of plain + gentle-slope land, where check dams / percolation tanks are feasible
  rabi_dep      0.10  rabi-season cropping dependence (cropping intensity): more people depend on dry-season water
  low_swc       0.05  fewer existing NREGA soil & water conservation works = more unmet scope

Each criterion is converted to a 0-1 percentile within Nashik (1 = highest priority), then weighted.
Missing columns are dropped and the remaining weights re-normalised.

Assumptions
- welldepth = cumulative delta_g (mm): negative slope = falling storage. delta_g, precipitation, runoff in mm/yr.
- moderate/severe = drought weeks; soge_dev = stage of extraction in %; areas in ha.
- Year column is an agricultural-year label castable to its start year.
- The ranking is a screening tool: field verification and local priorities must follow.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

WEIGHTS = {
    "gw_trend_mm_yr": (0.25, False),   # (weight, higher_is_more_priority)
    "dG_mean_mm": (0.15, False),
    "deficit_share": (0.10, True),
    "soge_dev": (0.10, True),
    "drought_weeks": (0.10, True),
    "runoff_ratio": (0.10, True),
    "plain_slopy_pct": (0.05, True),
    "cropping_intensity": (0.10, True),
    "swc_works": (0.05, False),
}


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Nashik")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--urgent", type=int, default=10)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(70)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha", "tehsil"], "static")
    require(a_r.columns, ["mws_id", "year", "delta_g", "welldepth", "precipitation", "runoff"], "annual")

    s_opt = [c for c in ["soge_dev", "class_name", "aquifer_class", "plain_area", "slopy_area",
                         "terrain_description"] if c in s_r.columns]
    a_opt = [c for c in ["moderate", "severe", "cropping_intensity", "soil_and_water_conservation"]
             if c in a_r.columns]
    static = s_r.df().select("mws_id", "tehsil", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    y0, y1 = int(annual["year"].min()), int(annual["year"].max())
    print(f"{args.district}: {static.height:,} MWS, years {y0}-{y1}")

    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))

    agg = [
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("deficit_share"),
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
    ]
    if {"moderate", "severe"} <= set(a_opt):
        agg.append((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks"))
    if "cropping_intensity" in a_opt:
        agg.append(pl.col("cropping_intensity").mean())
    if "soil_and_water_conservation" in a_opt:
        agg.append(pl.col("soil_and_water_conservation").sum().alias("swc_works"))

    m = annual.group_by("mws_id").agg(agg).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")
    if {"plain_area", "slopy_area"} <= set(m.columns):
        m = m.with_columns((100 * (pl.col("plain_area") + pl.col("slopy_area")) / pl.col("area_ha")).alias("plain_slopy_pct"))
    if "swc_works" in m.columns:  # normalise by area (works per 1000 ha) so large MWS are not penalised
        m = m.with_columns((1000 * pl.col("swc_works") / pl.col("area_ha")).alias("swc_works"))

    used = {k: v for k, v in WEIGHTS.items() if k in m.columns}
    dropped = sorted(set(WEIGHTS) - set(used))
    if dropped:
        print(f"note: criteria not available and dropped: {dropped}")
    total_w = sum(w for w, _ in used.values())
    print("\nCriteria and weights used (re-normalised):")
    for k, (w, hi) in used.items():
        print(f"  {k:20s} weight={w / total_w:.3f}  priority when {'high' if hi else 'low'}")

    def score(col, hi):
        r = pl.col(col).rank("average") / pl.col(col).count()
        return (r if hi else 1 - r + 1 / pl.col(col).count()).fill_null(0.5).alias(f"s_{col}")

    m = m.with_columns([score(c, hi) for c, (_, hi) in used.items()])
    m = m.with_columns(
        pl.sum_horizontal([pl.col(f"s_{c}") * (w / total_w) for c, (w, _) in used.items()]).alias("priority_score")
    ).sort("priority_score", descending=True).with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    # Short, human-readable reason: the three criteria that contribute most to each MWS score
    contrib_cols = [f"s_{c}" for c in used]
    def reasons(row):
        parts = sorted(((row[f"s_{c}"] * used[c][0], c) for c in used), reverse=True)[:3]
        return "; ".join(f"{c}={row[c]:.2f}" if isinstance(row[c], float) else f"{c}={row[c]}" for _, c in parts)

    top = m.head(args.n)
    top = top.with_columns(pl.Series("main_reasons", [reasons(r) for r in top.iter_rows(named=True)]))

    show = ["rank", "mws_id", "tehsil", "priority_score", "area_ha", "gw_trend_mm_yr", "dG_mean_mm",
            "deficit_share"] + [c for c in ["soge_dev", "class_name", "drought_weeks", "runoff_ratio",
                                            "plain_slopy_pct", "cropping_intensity", "swc_works"] if c in top.columns]

    print(f"\n=== Top {args.urgent}: most urgent MWS ===")
    print(top.head(args.urgent).select(show + ["main_reasons"]))
    print(f"\n=== Recommended {args.n} MWS for recharge funding ===")
    print(top.select(show))

    print("\n=== How the selected MWS differ from the rest of the district (medians) ===")
    cmp_cols = [c for c in ["gw_trend_mm_yr", "dG_mean_mm", "deficit_share", "soge_dev", "drought_weeks",
                            "runoff_ratio", "plain_slopy_pct", "cropping_intensity", "P_mm"] if c in m.columns]
    print(m.with_columns((pl.col("rank") <= args.n).alias("selected")).group_by("selected")
          .agg(pl.len().alias("n_mws"), *[pl.col(c).median() for c in cmp_cols]).sort("selected"))

    print("\n=== Selected MWS by tehsil ===")
    print(top.group_by("tehsil").agg(pl.len().alias("n_selected"), pl.col("area_ha").sum())
          .sort("n_selected", descending=True))

    # Robustness: how stable is the top-n if weights change? (need-only vs equal weights)
    def rank_with(wmap):
        tw = sum(wmap.values())
        s = m.with_columns(pl.sum_horizontal([pl.col(f"s_{c}") * (w / tw) for c, w in wmap.items()]).alias("alt"))
        return set(s.sort("alt", descending=True).head(args.n)["mws_id"].to_list())
    base = set(top["mws_id"].to_list())
    need_only = {c: used[c][0] for c in ["gw_trend_mm_yr", "dG_mean_mm", "deficit_share", "soge_dev", "drought_weeks"] if c in used}
    equal = {c: 1.0 for c in used}
    print(f"\nRobustness: overlap of top {args.n} with need-only weights: {len(base & rank_with(need_only))}/{args.n}; "
          f"with equal weights: {len(base & rank_with(equal))}/{args.n}")


if __name__ == "__main__":
    main()
```

The first tables give the 10 most urgent MWS and the full 50, each with its score (0-1, higher = higher priority) and the raw values behind it (gw_trend in mm/yr, dG in mm/yr, extraction stage, drought weeks, runoff ratio); main_reasons names the criteria that drive the score.
The "selected vs rest" table is the justification in one view: the selected MWS should show clearly more negative groundwater trends and higher extraction or drought exposure.
The tehsil table shows whether funding clusters geographically, which can help logistics or may point to an equity concern.
The robustness line shows how many of the 50 stay selected under other weightings; MWS selected under all weightings are the safest picks.
Weights are a stated judgement: change WEIGHTS at the top of the script to match district priorities.
