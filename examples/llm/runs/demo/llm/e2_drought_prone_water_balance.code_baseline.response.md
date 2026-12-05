```python
"""
Water balance in drought-prone micro-watersheds (MWS) of India, from CoRE Stack data via CoRE Lens.

Approach
1. Load annual hydrology (precipitation, et, runoff, delta_g, welldepth) and drought (moderate, severe)
   for MWS in a set of states that contain most of India's drought-prone area (configurable).
2. Mark a year as a "drought year" for an MWS when it had >= --drought-weeks weeks of moderate + severe
   drought. An MWS is "drought-prone" when its drought-year frequency >= --prone-freq.
3. Compare the long-term water balance (P = ET + Q + dG) of drought-prone vs other MWS, by state,
   and within drought-prone MWS compare drought years with normal years.
4. Check whether groundwater storage (welldepth) is trending down in drought-prone MWS.

Assumptions (check them against the CoRE Stack documentation)
- precipitation, et, runoff, delta_g are annual depths in mm; delta_g ~ P - ET - Q (net groundwater change).
- welldepth is the cumulative sum of delta_g (mm), so a negative OLS slope means falling groundwater storage.
- moderate / severe are counts of weeks in moderate / severe drought during the (kharif) season.
- The year column is an agricultural-year label that can be cast to an integer start year.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

DEFAULT_STATES = [
    "Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Andhra Pradesh",
    "Telangana", "Madhya Pradesh", "Tamil Nadu", "Jharkhand", "Odisha",
]
HYDRO = ["precipitation", "et", "runoff", "delta_g", "welldepth"]
DROUGHT = ["moderate", "severe"]


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def year_as_int(df):
    """Agricultural-year labels may be ints or strings like '2017_2018'; keep the start year as int."""
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES)
    ap.add_argument("--drought-weeks", type=int, default=4, help="moderate+severe weeks that make a drought year")
    ap.add_argument("--prone-freq", type=float, default=0.3, help="share of drought years that makes an MWS drought-prone")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, state=args.states)
    view = aoi.mws

    static_r = view.static
    annual_r = view.annual
    require(static_r, ["mws_id", "state", "district", "area_ha"], "static")
    require(annual_r, ["mws_id", "year"] + HYDRO + DROUGHT, "annual")

    static = static_r.df().select("mws_id", "state", "district", "area_ha",
                                  *[c for c in ["aquifer_class"] if c in static_r.columns])
    annual = year_as_int(annual_r.df()).drop_nulls(subset=["precipitation", "et", "runoff", "delta_g"])
    years = sorted(annual["year"].unique().to_list())
    print(f"MWS: {static.height:,}  |  years: {years[0]}-{years[-1]} ({len(years)})  |  states: {', '.join(args.states)}")

    # --- 1. Drought years and drought-prone MWS -------------------------------------------------
    annual = annual.with_columns(
        ((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)) >= args.drought_weeks).alias("drought_year")
    )
    per_mws = (
        annual.group_by("mws_id")
        .agg(
            pl.col("drought_year").mean().alias("drought_freq"),
            pl.col("precipitation").mean().alias("P_mm"),
            pl.col("et").mean().alias("ET_mm"),
            pl.col("runoff").mean().alias("Q_mm"),
            pl.col("delta_g").mean().alias("dG_mm"),
            (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
            pl.len().alias("n_years"),
        )
        .with_columns(
            (pl.col("drought_freq") >= args.prone_freq).alias("drought_prone"),
            (pl.col("ET_mm") / pl.col("P_mm")).alias("ET_over_P"),
            (pl.col("Q_mm") / pl.col("P_mm")).alias("Q_over_P"),
            (pl.col("dG_mm") / pl.col("P_mm")).alias("dG_over_P"),
            # closure residual: what P does not account for after ET, Q and dG (soil moisture, errors)
            (pl.col("P_mm") - pl.col("ET_mm") - pl.col("Q_mm") - pl.col("dG_mm")).alias("residual_mm"),
        )
        .join(static, on="mws_id", how="left")
    )

    # --- 2. Groundwater storage trend (welldepth slope, mm/yr) ----------------------------------
    trend = annual_r.stats.change("welldepth", years[0], years[-1], method=ChangeMethod.TREND).df()
    per_mws = per_mws.join(trend.select("mws_id", pl.col("slope").alias("welldepth_slope_mm_yr")), on="mws_id", how="left")

    metrics = ["P_mm", "ET_mm", "Q_mm", "dG_mm", "ET_over_P", "Q_over_P", "dG_over_P",
               "residual_mm", "share_deficit_years", "welldepth_slope_mm_yr"]

    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_float_precision(2)

    print("\n=== 1. Drought-prone vs other MWS: mean annual water balance (MWS medians) ===")
    print(per_mws.group_by("drought_prone").agg(pl.len().alias("n_mws"),
                                                 *[pl.col(m).median() for m in metrics]).sort("drought_prone"))

    # Statistical test: is net groundwater change lower in drought-prone MWS?
    try:
        from scipy.stats import mannwhitneyu
        a = per_mws.filter(pl.col("drought_prone"))["dG_mm"].drop_nulls().to_numpy()
        b = per_mws.filter(~pl.col("drought_prone"))["dG_mm"].drop_nulls().to_numpy()
        if len(a) > 2 and len(b) > 2:
            u, p = mannwhitneyu(a, b, alternative="two-sided")
            print(f"Mann-Whitney on mean dG (prone vs other): U={u:.0f}, p={p:.3g}")
    except ImportError:
        print("scipy not installed: skipping test")

    print("\n=== 2. Drought-prone MWS by state (medians) ===")
    prone = per_mws.filter(pl.col("drought_prone"))
    print(
        per_mws.group_by("state").agg(
            pl.len().alias("n_mws"),
            pl.col("drought_prone").mean().alias("share_prone"),
        ).join(
            prone.group_by("state").agg(*[pl.col(m).median() for m in
                                          ["P_mm", "ET_over_P", "Q_over_P", "dG_mm", "share_deficit_years",
                                           "welldepth_slope_mm_yr"]],
                                        (pl.col("welldepth_slope_mm_yr") < 0).mean().alias("share_declining")),
            on="state", how="left",
        ).sort("share_prone", descending=True)
    )

    # --- 3. Drought years vs normal years inside drought-prone MWS ------------------------------
    print("\n=== 3. Inside drought-prone MWS: drought years vs normal years (MWS-year medians) ===")
    ay = annual.join(prone.select("mws_id"), on="mws_id", how="semi")
    print(ay.group_by("drought_year").agg(
        pl.len().alias("n_mws_years"),
        pl.col("precipitation").median().alias("P_mm"),
        pl.col("et").median().alias("ET_mm"),
        pl.col("runoff").median().alias("Q_mm"),
        pl.col("delta_g").median().alias("dG_mm"),
        (pl.col("et") / pl.col("precipitation")).median().alias("ET_over_P"),
        (pl.col("delta_g") < 0).mean().alias("share_dG_negative"),
    ).sort("drought_year"))

    print("\n=== 4. Year-by-year water balance across drought-prone MWS (area-weighted means, mm) ===")
    w = ay.join(static.select("mws_id", "area_ha"), on="mws_id", how="left")
    wm = lambda c: ((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").filter(pl.col(c).is_not_null()).sum()).alias(c)
    print(w.group_by("year").agg(wm("precipitation"), wm("et"), wm("runoff"), wm("delta_g"),
                                 pl.col("drought_year").mean().alias("share_mws_in_drought")).sort("year"))

    print("\n=== 5. Most stressed drought-prone MWS (lowest groundwater trend) ===")
    print(prone.sort("welldepth_slope_mm_yr").select(
        "mws_id", "state", "district", "drought_freq", "P_mm", "ET_over_P", "dG_mm",
        "share_deficit_years", "welldepth_slope_mm_yr").head(20))

    if "aquifer_class" in per_mws.columns:
        print("\n=== 6. Drought-prone MWS by aquifer class ===")
        print(prone.group_by("aquifer_class").agg(pl.len().alias("n_mws"),
                                                  pl.col("dG_mm").median(),
                                                  pl.col("welldepth_slope_mm_yr").median(),
                                                  (pl.col("welldepth_slope_mm_yr") < 0).mean().alias("share_declining"))
              .sort("n_mws", descending=True))


if __name__ == "__main__":
    main()
```

Section 1 compares the long-term water balance (P = ET + Q + dG, mm/yr) of drought-prone MWS with the others; ET/P near 1 and negative dG mean little water is left for recharge.
Section 2 shows where drought-prone MWS are concentrated and the share of them whose groundwater storage (welldepth slope) is falling.
Section 3 shows how much recharge (dG) drops in drought years, and section 4 shows the basin-wide year-by-year balance.
Section 5 lists the MWS with the steepest groundwater decline, as candidates for field checks.
The thresholds (--drought-weeks, --prone-freq) are assumptions: rerun with other values to check that the conclusions hold.
