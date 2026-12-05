```python
"""
Hydrological health of the Krishna and Godavari basins over the last decade: which is under more stress, and why?

Indicators per micro-watershed (MWS), then summarised per basin
  Supply      : precipitation (mm/yr) and its trend
  Use / loss  : ET/P (share of rain evaporated), runoff/P
  Groundwater : mean delta_g (mm/yr), share of deficit years, welldepth trend (mm/yr), CGWB stage of extraction
  Surface water: share of kharif surface-water extent still present in rabi / zaid
  Drought     : mean moderate+severe drought weeks per year
  Demand      : cropping intensity and its trend
A basin is "more stressed" if most indicators are worse. The "why" is explored by comparing the drivers
(rainfall, ET/P, cropping intensity, aquifer type) and by checking whether basin differences in groundwater
trend persist within the same aquifer class and rainfall band.

Assumptions
- precipitation, et, runoff, delta_g in mm/yr; welldepth = cumulative delta_g (mm): negative slope = depletion.
- swb seasonal areas in ha. moderate/severe = weeks in drought. Year = agricultural-year label (start year).
- "Last decade" = the 10 most recent years in the data (--years).
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

BASINS = ["Krishna", "Godavari"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def ols(col):
    x, y = pl.col("year").cast(pl.Float64), pl.col(col)
    m = y.is_not_null()
    xm, ym = x.filter(m), y.filter(m)
    return (((xm - xm.mean()) * (ym - ym.mean())).sum() / ((xm - xm.mean()) ** 2).sum()).alias(f"{col}_trend")


def load(data_root, basin, n_years):
    view = AoI(data_root, basin_name=basin).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha"], f"{basin} static")
    require(a_r.columns, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"], f"{basin} annual")
    opt = [c for c in ["moderate", "severe", "kharif_area", "rabi_area", "zaid_area", "cropping_intensity"]
           if c in a_r.columns]
    missing = {"moderate", "severe", "kharif_area", "rabi_area", "zaid_area", "cropping_intensity"} - set(opt)
    if missing:
        print(f"  note [{basin}]: optional columns not found: {sorted(missing)}")
    s_opt = [c for c in ["aquifer_class", "class_name", "soge_dev", "state"] if c in s_r.columns]

    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    a = year_as_int(a_r.df())
    last = a["year"].max()
    first = max(a["year"].min(), last - n_years + 1)
    a = a.filter(pl.col("year").is_between(first, last))

    # cross-check: CoRE Lens TREND for welldepth over the same window
    lens = a_r.stats.change("welldepth", first, last, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))

    agg = [
        pl.col("precipitation").mean().alias("P_mm"), ols("precipitation"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("ET_over_P"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("Q_over_P"),
        pl.col("delta_g").mean().alias("dG_mm"),
        (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
    ]
    if {"moderate", "severe"} <= set(opt):
        agg.append((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks"))
    if {"kharif_area", "rabi_area"} <= set(opt):
        agg.append((pl.col("rabi_area").sum() / pl.col("kharif_area").sum()).alias("rabi_sw_retention"))
    if {"kharif_area", "zaid_area"} <= set(opt):
        agg.append((pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_sw_retention"))
    if "cropping_intensity" in opt:
        agg += [pl.col("cropping_intensity").mean().alias("CI"), ols("cropping_intensity")]

    per_mws = a.group_by("mws_id").agg(agg).join(lens, on="mws_id", how="left") \
        .join(static, on="mws_id", how="left").with_columns(pl.lit(basin).alias("basin"))
    yearly = a.join(static.select("mws_id", "area_ha"), on="mws_id").group_by("year").agg(
        *[((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").sum()).alias(c)
          for c in ["precipitation", "et", "runoff", "delta_g"]],
        (pl.col("delta_g") < 0).mean().alias("share_mws_deficit"),
    ).with_columns(pl.lit(basin).alias("basin")).sort("year")
    return per_mws, yearly, (first, last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--years", type=int, default=10)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(3)

    AoI.register(MWSEntity)
    per, yr = [], []
    for b in BASINS:
        p, y, (f, l) = load(args.data, b, args.years)
        print(f"{b}: {p.height:,} MWS, {p['area_ha'].sum():,.0f} ha, years {f}-{l}")
        per.append(p)
        yr.append(y)
    mws = pl.concat(per, how="diagonal_relaxed")
    yearly = pl.concat(yr, how="diagonal_relaxed")

    # Direction: True if a HIGHER value means MORE stress
    indicators = {
        "P_mm": False, "precipitation_trend": False, "ET_over_P": True, "Q_over_P": None,
        "dG_mm": False, "share_deficit_years": True, "gw_trend_mm_yr": False,
        "drought_weeks": True, "rabi_sw_retention": False, "zaid_sw_retention": False,
        "CI": True, "cropping_intensity_trend": True, "soge_dev": True,
    }
    indicators = {k: v for k, v in indicators.items() if k in mws.columns}

    print("\n=== 1. Indicator comparison (per-MWS medians; Mann-Whitney test between basins) ===")
    rows = []
    for ind, worse_high in indicators.items():
        k = mws.filter(pl.col("basin") == "Krishna")[ind].drop_nulls().to_numpy()
        g = mws.filter(pl.col("basin") == "Godavari")[ind].drop_nulls().to_numpy()
        k, g = k[np.isfinite(k)], g[np.isfinite(g)]
        if len(k) < 5 or len(g) < 5:
            continue
        p = ss.mannwhitneyu(k, g).pvalue
        mk, mg = float(np.median(k)), float(np.median(g))
        worse = "-" if worse_high is None or mk == mg else (
            "Krishna" if (mk > mg) == worse_high else "Godavari")
        # effect size: rank-biserial correlation
        u = ss.mannwhitneyu(k, g).statistic
        rows.append({"indicator": ind, "Krishna_median": mk, "Godavari_median": mg,
                     "effect_rank_biserial": 2 * u / (len(k) * len(g)) - 1, "p": p,
                     "more_stressed": worse})
    comp = pl.DataFrame(rows)
    print(comp)
    tally = comp.filter(pl.col("more_stressed") != "-").group_by("more_stressed").len()
    print("\nIndicators on which each basin is worse:")
    print(tally)

    print("\n=== 2. Share of MWS with falling groundwater storage, and CGWB category mix ===")
    print(mws.group_by("basin").agg(pl.len().alias("n_mws"),
                                    (pl.col("gw_trend_mm_yr") < 0).mean().alias("share_gw_falling"),
                                    (pl.col("dG_mm") < 0).mean().alias("share_mean_dG_negative")))
    if "class_name" in mws.columns:
        print(mws.group_by("basin", "class_name").agg(pl.col("area_ha").sum())
              .with_columns((pl.col("area_ha") / pl.col("area_ha").sum().over("basin")).alias("share_area"))
              .sort("basin", "class_name"))

    print("\n=== 3. Basin water balance per year (area-weighted, mm) ===")
    print(yearly.pivot(on="basin", index="year", values=["precipitation", "et", "delta_g"]).sort("year"))

    # --- 4. Why? Compare drivers, and compare like with like ------------------------------------
    print("\n=== 4. Why: is the difference in groundwater trend explained by rainfall, aquifer or cropping? ===")
    if "aquifer_class" in mws.columns:
        print("Aquifer class mix (share of MWS):")
        print(mws.group_by("basin", "aquifer_class").len()
              .with_columns((pl.col("len") / pl.col("len").sum().over("basin")).alias("share")).sort("basin", "aquifer_class"))
    banded = mws.with_columns(pl.col("P_mm").qcut(4, labels=["P_q1 dry", "P_q2", "P_q3", "P_q4 wet"],
                                                  allow_duplicates=True).alias("rain_band"))
    keys = ["rain_band"] + (["aquifer_class"] if "aquifer_class" in mws.columns else [])
    strat = banded.group_by(*keys, "basin").agg(pl.len().alias("n"), pl.col("gw_trend_mm_yr").median(),
                                                pl.col("ET_over_P").median(),
                                                *([pl.col("CI").median()] if "CI" in mws.columns else []))
    print("\nGroundwater trend within the same rainfall band (and aquifer class): if the gap between basins persists,")
    print("rainfall/geology alone does not explain it.")
    print(strat.filter(pl.col("n") >= 20).pivot(on="basin", index=keys, values="gw_trend_mm_yr").sort(keys))

    # Simple multivariable model: gw trend ~ basin + rainfall + ET/P + CI (+ aquifer dummies)
    xcols = [c for c in ["P_mm", "precipitation_trend", "ET_over_P", "CI", "cropping_intensity_trend"] if c in mws.columns]
    d = mws.select("gw_trend_mm_yr", "basin", *xcols, *(["aquifer_class"] if "aquifer_class" in mws.columns else [])).drop_nulls()
    d = d.filter(pl.all_horizontal([pl.col(c).is_finite() for c in ["gw_trend_mm_yr", *xcols]]))
    X = [np.ones(d.height), (d["basin"] == "Krishna").cast(pl.Float64).to_numpy()]
    names = ["intercept", "is_Krishna"]
    for c in xcols:
        v = d[c].to_numpy().astype(float)
        X.append((v - v.mean()) / (v.std() or 1))
        names.append(f"z_{c}")
    if "aquifer_class" in d.columns:
        for cls in d["aquifer_class"].unique().to_list()[1:]:
            X.append((d["aquifer_class"] == cls).cast(pl.Float64).to_numpy())
            names.append(f"aq_{cls}")
    X = np.column_stack(X)
    yv = d["gw_trend_mm_yr"].to_numpy().astype(float)
    beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
    resid = yv - X @ beta
    dof = max(1, len(yv) - X.shape[1])
    se = np.sqrt(np.diag(np.linalg.pinv(X.T @ X)) * (resid @ resid) / dof)
    print("\nOLS: groundwater trend (mm/yr) ~ basin + drivers (standardised). "
          "Compare is_Krishna with the raw median gap in section 1:")
    print(pl.DataFrame({"term": names, "coef": beta, "se": se, "t": beta / se}))


if __name__ == "__main__":
    main()
```

Section 1 is the verdict table: for each indicator it gives the two basin medians, an effect size (rank-biserial; near 0 means no real difference) and which basin is worse; the tally counts the indicators on which each basin is worse.
Sections 2-3 show how widespread groundwater decline is and how the basin water balance varied year by year (dry years show up in both basins).
Section 4 explains the difference: if the Krishna-Godavari gap in groundwater trend remains within the same rainfall band and aquifer class, and is_Krishna stays large in the OLS, then demand (ET/P, cropping intensity) rather than rainfall is the more likely cause.
With large n, p-values will be tiny; base the conclusion on the medians and effect sizes.
