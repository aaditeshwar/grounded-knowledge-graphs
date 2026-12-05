```python
"""
Godavari basin: do micro-watersheds (MWS) with more forest cover show better groundwater recharge,
and has that relationship changed over the past decade?

Approach
- Forest cover = tree_forest_area (annual LULC, ha) / area_ha, as a % of the MWS.
- Recharge = delta_g (annual net groundwater change, mm). Because rainfall drives recharge and forested
  MWS may get more rain, we also use recharge efficiency = delta_g / precipitation, and a partial
  correlation that removes the effect of rainfall.
- For every year: Spearman correlation across MWS between forest % and recharge.
  The change over the decade = trend of the yearly correlations + a comparison of an early and a late period
  (Fisher z test on the period-mean correlations).
- Geology matters (hard rock vs alluvium), so the correlation is also computed within aquifer classes.

Assumptions
- precipitation, delta_g in mm/yr; tree_forest_area and area_ha in hectares.
- The year column is an agricultural-year label castable to its start year.
- Correlation is cross-sectional association, not causation (terrain, soils and land use co-vary with forest).
"""
import argparse
import math
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import CorrelateMethod


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def spearman(x, y):
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 10:
        return np.nan, np.nan, int(m.sum())
    r, p = ss.spearmanr(x[m], y[m])
    return float(r), float(p), int(m.sum())


def partial_spearman(x, y, z):
    """Spearman correlation of x and y after removing the linear effect of z on the ranks."""
    m = ~(np.isnan(x) | np.isnan(y) | np.isnan(z))
    if m.sum() < 10:
        return np.nan, np.nan
    rx, ry, rz = (ss.rankdata(v[m]) for v in (x, y, z))
    res = lambda a: a - np.polyval(np.polyfit(rz, a, 1), rz)
    r, p = ss.pearsonr(res(rx), res(ry))
    return float(r), float(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--years", type=int, default=10, help="length of the 'past decade' window")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, basin_name=args.basin)
    view = aoi.mws
    static_r, annual_r = view.static, view.annual
    require(static_r, ["mws_id", "area_ha"], "static")
    require(annual_r, ["mws_id", "year", "tree_forest_area", "delta_g", "precipitation"], "annual")

    keep = ["mws_id", "area_ha"] + [c for c in ["aquifer_class", "district"] if c in static_r.columns]
    static = static_r.df().select(keep)
    df = (
        year_as_int(annual_r.df())
        .select("mws_id", "year", "tree_forest_area", "delta_g", "precipitation")
        .join(static, on="mws_id", how="left")
        .filter(pl.col("area_ha") > 0)
        .with_columns(
            (100 * pl.col("tree_forest_area") / pl.col("area_ha")).clip(0, 100).alias("forest_pct"),
            (pl.col("delta_g") / pl.col("precipitation")).alias("recharge_eff"),
        )
    )
    last = df["year"].max()
    first = max(df["year"].min(), last - args.years + 1)
    df = df.filter(pl.col("year").is_between(first, last))
    years = sorted(df["year"].unique().to_list())
    print(f"{args.basin}: {df['mws_id'].n_unique():,} MWS, years {first}-{last}")

    pl.Config.set_tbl_rows(40)
    pl.Config.set_float_precision(3)

    # --- 1. Whole-decade picture with CoRE Lens: MWS means, pooled correlation ------------------
    decade = (
        annual_r.derive("forest_pct", 100 * pl.col("tree_forest_area") / pl.col("area_ha"))
        if "area_ha" in annual_r.columns else None
    )
    if decade is not None:
        means = decade.aggregate(pl.col("forest_pct").mean(), pl.col("delta_g").mean(), by=None)
        print("\n=== 1a. CoRE Lens pooled Spearman, MWS means over all years ===")
        print(means.stats.correlate(["forest_pct", "delta_g"], method=CorrelateMethod.SPEARMAN).df())

    mws_mean = df.group_by("mws_id").agg(
        pl.col("forest_pct").mean(), pl.col("delta_g").mean(), pl.col("precipitation").mean(),
        pl.col("recharge_eff").mean(), *[pl.col(c).first() for c in keep if c not in ("mws_id",)],
    )
    print("\n=== 1b. Recharge by forest-cover quintile (decade means per MWS, medians) ===")
    q = mws_mean.with_columns(pl.col("forest_pct").qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"],
                                                         allow_duplicates=True).alias("forest_quintile"))
    print(q.group_by("forest_quintile").agg(
        pl.len().alias("n_mws"), pl.col("forest_pct").median(), pl.col("precipitation").median(),
        pl.col("delta_g").median().alias("dG_mm"), pl.col("recharge_eff").median(),
        (pl.col("delta_g") > 0).mean().alias("share_positive_dG"),
    ).sort("forest_quintile"))

    x, y, z = (mws_mean[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
    r, p, n = spearman(x, y)
    pr, pp = partial_spearman(x, y, z)
    r2, p2, _ = spearman(x, mws_mean["recharge_eff"].to_numpy().astype(float))
    print(f"forest% vs dG: rho={r:.3f} (p={p:.2g}, n={n}); controlling rainfall: rho={pr:.3f} (p={pp:.2g}); "
          f"forest% vs dG/P: rho={r2:.3f} (p={p2:.2g})")

    if "aquifer_class" in mws_mean.columns:
        print("\n=== 1c. Within aquifer classes (decade means) ===")
        rows = []
        for cls, g in mws_mean.group_by("aquifer_class"):
            gx, gy, gz = (g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
            rr, rp, rn = spearman(gx, gy)
            prr, _ = partial_spearman(gx, gy, gz)
            rows.append({"aquifer_class": cls[0], "n_mws": rn, "rho": rr, "p": rp, "partial_rho_rain": prr})
        print(pl.DataFrame(rows).sort("n_mws", descending=True))

    # --- 2. Year-by-year correlation: has the relationship changed? -----------------------------
    rows = []
    for yr in years:
        g = df.filter(pl.col("year") == yr)
        gx, gy, gz = (g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
        rr, rp, rn = spearman(gx, gy)
        prr, prp = partial_spearman(gx, gy, gz)
        rows.append({"year": yr, "n_mws": rn, "rho_forest_dG": rr, "p": rp, "partial_rho_rain": prr,
                     "partial_p": prp, "median_forest_pct": float(np.nanmedian(gx)),
                     "median_P_mm": float(np.nanmedian(gz))})
    yearly = pl.DataFrame(rows)
    print("\n=== 2. Cross-sectional Spearman(forest %, delta_g) per year ===")
    print(yearly)

    ok = yearly.drop_nans(subset=["rho_forest_dG"]).drop_nulls(subset=["rho_forest_dG"])
    if ok.height >= 4:
        t = ss.linregress(ok["year"].to_numpy(), ok["rho_forest_dG"].to_numpy())
        tp = ss.linregress(ok["year"].to_numpy(), ok["partial_rho_rain"].fill_nan(None).fill_null(strategy="mean").to_numpy())
        print(f"Trend in yearly rho: {t.slope:+.4f}/yr (p={t.pvalue:.2g}); "
              f"rain-controlled: {tp.slope:+.4f}/yr (p={tp.pvalue:.2g})")

    # Early vs late half of the decade, on MWS means within each half (Fisher z test)
    mid = years[len(years) // 2]
    out = []
    for name, lo, hi in [("early", years[0], mid - 1), ("late", mid, years[-1])]:
        g = df.filter(pl.col("year").is_between(lo, hi)).group_by("mws_id").agg(
            pl.col("forest_pct").mean(), pl.col("delta_g").mean())
        rr, rp, rn = spearman(*(g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g")))
        out.append((name, lo, hi, rr, rp, rn))
    print("\n=== 3. Early vs late period ===")
    for name, lo, hi, rr, rp, rn in out:
        print(f"{name:5s} {lo}-{hi}: rho={rr:.3f} (p={rp:.2g}, n={rn})")
    (_, _, _, r1, _, n1), (_, _, _, r2_, _, n2) = out
    if all(np.isfinite([r1, r2_])) and min(n1, n2) > 3:
        zdiff = (math.atanh(r2_) - math.atanh(r1)) / math.sqrt(1 / (n1 - 3) + 1 / (n2 - 3))
        print(f"Fisher z for change in rho: z={zdiff:.2f}, p={2 * (1 - ss.norm.cdf(abs(zdiff))):.2g} "
              "(approximate: Fisher z assumes Pearson-like sampling)")

    # Did MWS that gained forest also gain recharge?
    ch = df.group_by("mws_id").agg(
        pl.col("forest_pct").filter(pl.col("year") >= mid).mean().sub(
            pl.col("forest_pct").filter(pl.col("year") < mid).mean()).alias("d_forest_pct"),
        pl.col("delta_g").filter(pl.col("year") >= mid).mean().sub(
            pl.col("delta_g").filter(pl.col("year") < mid).mean()).alias("d_dG_mm"),
    )
    rr, rp, rn = spearman(*(ch[c].to_numpy().astype(float) for c in ("d_forest_pct", "d_dG_mm")))
    print(f"Change in forest % vs change in dG (late minus early): rho={rr:.3f} (p={rp:.2g}, n={rn})")


if __name__ == "__main__":
    main()
```

Section 1 answers "more forest, better recharge?": look at the quintile table (does median dG or dG/P rise from Q1 to Q5?) and at the rho after controlling for rainfall.
Section 1c checks whether the link holds within each aquifer class or is only a geology/rainfall effect.
Sections 2-3 answer "has it changed": the yearly rho series, its trend per year, and the early-vs-late Fisher z test.
The last line tests whether MWS that gained forest also gained recharge, which is closer to a causal check than the cross-sectional rho.
With thousands of MWS, small rho values can be significant: judge the effect size (rho, quintile gaps in mm), not only the p-values.
