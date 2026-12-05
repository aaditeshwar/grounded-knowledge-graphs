```python
"""
Exploratory analysis: land-use change and water availability in peninsular India (CoRE Stack via CoRE Lens).

Questions explored
 A. What land-use change happened? (annual LULC trends per micro-watershed (MWS): built-up, tree/forest,
    shrub/scrub, barren, surface water; cropping intensity; static change layers: tree-cover loss,
    urbanisation, degradation)
 B. What happened to water? (groundwater: delta_g and welldepth trend; surface water: swb area by season)
 C. Are they related? Cross-sectional Spearman correlations between land-use trends and water trends,
    controlling for rainfall trend, and within aquifer classes; plus within-MWS (year-to-year) correlations.

Assumptions
- "Peninsular India" = states south of roughly the Narmada (editable with --states).
- LULC areas and swb areas are in hectares; normalised by area_ha to % of MWS so MWS of different size compare.
- precipitation, et, runoff, delta_g in mm/yr; welldepth = cumulative delta_g (mm): negative slope = depletion.
- Trends are OLS slopes per year over the full record (CoRE Lens stats.change TREND).
- Year column is an agricultural-year label castable to its start year.
- Correlation is association only; many tests are run, so a Benjamini-Hochberg correction is applied.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

DEFAULT_STATES = ["Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh", "Tamil Nadu",
                  "Kerala", "Goa", "Odisha", "Chhattisgarh"]
LULC = ["built_up_area", "tree_forest_area", "shrub_scrub_area", "barrenlands_area",
        "k_water_area", "kr_water_area", "krz_water_area"]
CROP = ["cropping_intensity", "doubly_cropped_area", "single_cropped_area"]
WATER_A = ["delta_g", "welldepth", "precipitation", "et", "runoff"]
SWB = ["total_area", "rabi_area", "zaid_area"]
STATIC_CHANGE = ["total_tree_cover_decrease_area", "forest_to_farm_area", "total_tree_cover_increase_area",
                 "total_urbanization_area", "tree_farm_to_built_up_area", "total_degradation_area",
                 "farm_to_barren_area"]


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def present(cols_avail, wanted, label, required=()):
    missing_req = [c for c in required if c not in cols_avail]
    if missing_req:
        sys.exit(f"[{label}] required columns missing: {missing_req}. Available: {sorted(cols_avail)}")
    miss = [c for c in wanted if c not in cols_avail]
    if miss:
        print(f"  note [{label}]: columns not found, skipped: {miss}")
    return [c for c in wanted if c in cols_avail]


def bh(p):
    p = np.asarray(p, float)
    out = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * len(pv) / (np.arange(len(pv)) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty_like(pv)
    res[order] = np.minimum(q, 1)
    out[ok] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(80)
    pl.Config.set_float_precision(3)

    AoI.register(MWSEntity)
    view = AoI(args.data, state=args.states).mws
    s_r, a_r = view.static, view.annual
    print("Checking columns")
    present(s_r.columns, [], "static", required=["mws_id", "area_ha", "state"])
    lulc = present(a_r.columns, LULC, "annual lulc", required=["mws_id", "year", "delta_g", "precipitation"])
    crop = present(a_r.columns, CROP, "annual ci")
    water = present(a_r.columns, WATER_A, "annual hydro")
    swb = present(a_r.columns, SWB, "annual swb")
    schg = present(s_r.columns, STATIC_CHANGE, "static change layers")
    extra = present(s_r.columns, ["aquifer_class", "district", "class_name"], "static context")

    static = s_r.df().select("mws_id", "state", "area_ha", *extra, *schg).filter(pl.col("area_ha") > 0)
    annual = year_as_int(a_r.df())
    years = sorted(annual["year"].unique().to_list())
    y0, y1 = years[0], years[-1]
    print(f"\n{static.height:,} MWS in {len(args.states)} states; years {y0}-{y1}")

    # Express areas as % of MWS area (row by row with CoRE Lens derive needs area_ha in annual; do it in Polars)
    area_cols = [c for c in lulc + swb + ["doubly_cropped_area", "single_cropped_area"] if c in annual.columns]
    annual = annual.join(static.select("mws_id", "area_ha"), on="mws_id", how="inner").with_columns(
        [(100 * pl.col(c) / pl.col("area_ha")).alias(c + "_pct") for c in area_cols])

    # --- A/B. Trends per MWS --------------------------------------------------------------------
    # CoRE Lens TREND for raw columns; same OLS slope in Polars for derived % columns.
    def ols_slope(col):
        x = pl.col("year").cast(pl.Float64)
        y = pl.col(col)
        m = y.is_not_null()
        xm, ym = x.filter(m), y.filter(m)
        return (((xm - xm.mean()) * (ym - ym.mean())).sum() / ((xm - xm.mean()) ** 2).sum()).alias(f"{col}_slope")

    trend_cols = [c + "_pct" for c in area_cols] + [c for c in crop if c == "cropping_intensity"] + water
    trends = annual.group_by("mws_id").agg([ols_slope(c) for c in trend_cols],
                                           pl.col("delta_g").mean().alias("dG_mean_mm"),
                                           pl.col("precipitation").mean().alias("P_mean_mm"))
    # Cross-check one slope with the CoRE Lens implementation
    lens_wd = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() if "welldepth" in water else None
    if lens_wd is not None:
        chk = trends.join(lens_wd.select("mws_id", "slope"), on="mws_id")
        print(f"check: median |Polars - CoRE Lens| welldepth slope = "
              f"{(chk['welldepth_slope'] - chk['slope']).abs().median():.4g}")

    data = trends.join(static, on="mws_id", how="inner").with_columns(
        [(100 * pl.col(c) / pl.col("area_ha")).alias(c + "_pct") for c in schg])

    print("\n=== A. Land-use change: distribution of per-MWS trends (percentage points of MWS area per year) ===")
    lu_trend = [c + "_pct_slope" for c in lulc if c + "_pct_slope" in data.columns] + \
               (["cropping_intensity_slope"] if "cropping_intensity_slope" in data.columns else [])
    print(data.select(lu_trend).describe())
    print("\nStatic change layers (% of MWS area):")
    print(data.select([c + "_pct" for c in schg]).describe())

    print("\n=== B. Water: per-MWS trends and means ===")
    w_trend = [c + "_slope" for c in water] + [c + "_pct_slope" for c in swb if c + "_pct_slope" in data.columns]
    print(data.select(w_trend + ["dG_mean_mm", "P_mean_mm"]).describe())
    print(f"share of MWS with falling groundwater storage (welldepth slope < 0): "
          f"{(data['welldepth_slope'] < 0).mean():.2f}" if "welldepth_slope" in data.columns else "")

    print("\nBy state (medians):")
    print(data.group_by("state").agg(pl.len().alias("n_mws"),
                                     *[pl.col(c).median() for c in lu_trend[:4] + w_trend[:2]]).sort("state"))

    # --- C1. Cross-sectional associations between land-use trends and water trends -------------
    drivers = lu_trend + [c + "_pct" for c in schg]
    outcomes = [c for c in ["welldepth_slope", "delta_g_slope", "dG_mean_mm", "et_slope", "runoff_slope",
                            "total_area_pct_slope", "rabi_area_pct_slope", "zaid_area_pct_slope"] if c in data.columns]
    rows = []
    P_tr = data["precipitation_slope"].to_numpy().astype(float) if "precipitation_slope" in data.columns else None
    for d in drivers:
        for o in outcomes:
            x, y = data[d].to_numpy().astype(float), data[o].to_numpy().astype(float)
            m = ~(np.isnan(x) | np.isnan(y))
            if P_tr is not None:
                m &= ~np.isnan(P_tr)
            if m.sum() < 30:
                continue
            r, p = ss.spearmanr(x[m], y[m])
            pr = np.nan
            if P_tr is not None:  # partial Spearman, removing rainfall trend
                rx, ry, rz = ss.rankdata(x[m]), ss.rankdata(y[m]), ss.rankdata(P_tr[m])
                res = lambda a: a - np.polyval(np.polyfit(rz, a, 1), rz)
                pr = ss.pearsonr(res(rx), res(ry))[0]
            rows.append({"driver": d, "outcome": o, "n": int(m.sum()), "rho": r, "p": p, "partial_rho_rain": pr})
    corr = pl.DataFrame(rows)
    if corr.height:
        corr = corr.with_columns(pl.Series("q_BH", bh(corr["p"].to_numpy())))
        print("\n=== C1. Spearman: land-use change vs water change across MWS (|rho| >= 0.1 and q < 0.05) ===")
        print(corr.filter((pl.col("rho").abs() >= 0.1) & (pl.col("q_BH") < 0.05))
              .sort(pl.col("rho").abs(), descending=True))
        print("(full matrix of rho:)")
        print(corr.pivot(on="outcome", index="driver", values="rho"))

    # --- C2. Same relations within aquifer classes (geology confounds both) ---------------------
    if "aquifer_class" in data.columns and "welldepth_slope" in data.columns:
        print("\n=== C2. Within aquifer classes: rho(driver, welldepth slope) ===")
        rows = []
        for (cls,), g in data.group_by("aquifer_class"):
            if g.height < 50:
                continue
            for d in drivers:
                x, y = g[d].to_numpy().astype(float), g["welldepth_slope"].to_numpy().astype(float)
                m = ~(np.isnan(x) | np.isnan(y))
                if m.sum() >= 30:
                    r, p = ss.spearmanr(x[m], y[m])
                    rows.append({"aquifer_class": cls, "driver": d, "n": int(m.sum()), "rho": r, "p": p})
        if rows:
            print(pl.DataFrame(rows).pivot(on="aquifer_class", index="driver", values="rho"))

    # --- C3. Within-MWS, year-to-year: are years with more built-up / cropping / forest wetter or drier
    # for groundwater, once each MWS's own mean and the regional year effect are removed? ----------
    print("\n=== C3. Within-MWS panel correlations (two-way demeaned: MWS and year effects removed) ===")
    panel_vars = [c for c in ["built_up_area_pct", "tree_forest_area_pct", "shrub_scrub_area_pct",
                              "barrenlands_area_pct", "cropping_intensity", "delta_g", "et", "total_area_pct"]
                  if c in annual.columns]
    dm = annual.select("mws_id", "year", *panel_vars).with_columns(
        [(pl.col(c) - pl.col(c).mean().over("mws_id") - pl.col(c).mean().over("year") + pl.col(c).mean())
         .alias(c) for c in panel_vars]).drop_nulls()
    rows = []
    for d in [c for c in panel_vars if c not in ("delta_g", "et", "total_area_pct")]:
        for o in [c for c in ("delta_g", "et", "total_area_pct") if c in panel_vars]:
            r, p = ss.pearsonr(dm[d].to_numpy(), dm[o].to_numpy())
            rows.append({"driver": d, "outcome": o, "r_within": r, "p": p, "n_mws_years": dm.height})
    if rows:
        print(pl.DataFrame(rows))

    # --- C4. Contrast groups: strongly urbanising / deforesting MWS vs the rest -----------------
    print("\n=== C4. Groundwater outcome by land-use-change group (median welldepth slope, mm/yr) ===")
    for d in [c for c in ["built_up_area_pct_slope", "tree_forest_area_pct_slope", "cropping_intensity_slope",
                          "total_tree_cover_decrease_area_pct", "total_urbanization_area_pct"] if c in data.columns]:
        g = data.with_columns(pl.col(d).qcut(5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"], allow_duplicates=True).alias("q"))
        print(f"\n{d} quintiles:")
        print(g.group_by("q").agg(pl.len().alias("n"), pl.col(d).median().alias("driver_median"),
                                  *[pl.col(c).median() for c in ["welldepth_slope", "dG_mean_mm", "et_slope"]
                                    if c in g.columns]).sort("q"))


if __name__ == "__main__":
    main()
```

Part A summarises what land use did (slopes in percentage points of MWS area per year), and part B what water did (welldepth/delta_g trends and seasonal surface-water area).
C1 is the main result: land-use-change vs water-change correlations that survive the multiple-testing correction, with partial_rho_rain showing whether they hold once rainfall trends are removed.
C2 checks whether the relations hold within each aquifer class, and C3 checks them within MWS over time (two-way demeaned), which is less exposed to geography confounding.
C4 gives quintile tables in physical units (mm/yr) that are easy to read and check.
Treat all of this as hypothesis-generating: LULC classification noise and co-varying factors (irrigation, rainfall) can drive the correlations.
