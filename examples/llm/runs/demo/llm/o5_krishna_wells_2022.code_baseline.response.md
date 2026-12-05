```python
"""
Krishna basin: farmers report wells drying up unusually early in 2022 despite normal rainfall.
Can CoRE Stack data explain it?

Hypotheses that the data can test (each compares 2022 with each MWS's own baseline years)
 H1 Rainfall total was normal but its TIMING/INTENSITY was not (late onset, long dry spells, rain packed into
    a few months) -> more runoff, less recharge.
 H2 Recharge (delta_g) was low even though rainfall was normal: runoff ratio up, or ET up.
 H3 Demand was higher: more rabi/zaid cropping (cropping intensity, double/triple cropped area) -> more pumping
    in the dry season, so wells drop earlier.
 H4 Carry-over: the preceding year(s) left groundwater storage low (welldepth already falling).
 H5 Surface water dried earlier (less rabi/zaid surface-water area), increasing reliance on wells.

Year labels: CoRE Stack years are agricultural years. Wells that dry "early in 2022" (Mar-Jun 2022) belong to
the agricultural year that started in mid-2021, while the 2022 monsoon belongs to the year starting mid-2022.
The script therefore analyses BOTH labels (--year and --year minus 1) and the monthly series around them.

Assumptions
- precipitation, et, runoff, delta_g in mm; welldepth = cumulative delta_g (mm).
- moderate/severe = drought weeks; dry_spell = number/length of dry spells; monsoon_onset = onset date or day.
- The year column is an agricultural-year label castable to its start year.
- "Normal rainfall" = annual precipitation within +-15% of the MWS's own baseline mean.
"""
import argparse
import sys

import numpy as np
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import AnomalyTsMethod


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def check(cols_avail, required, optional, label):
    miss = [c for c in required if c not in cols_avail]
    if miss:
        sys.exit(f"[{label}] missing required columns {miss}. Available: {sorted(cols_avail)}")
    absent = [c for c in optional if c not in cols_avail]
    if absent:
        print(f"  note [{label}]: optional columns not found: {absent}")
    return [c for c in optional if c in cols_avail]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Krishna")
    ap.add_argument("--year", type=int, default=2022)
    ap.add_argument("--baseline", type=int, nargs=2, default=None, help="baseline years, default: 5 years before")
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    check(s_r.columns, ["mws_id", "area_ha"], [], "static")
    core = ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"]
    opt = check(a_r.columns, core, ["precipitation_kharif", "monsoon_onset", "dry_spell", "moderate", "severe",
                                    "cropping_intensity", "doubly_cropped_area", "triply_cropped_area",
                                    "single_non_kharif_cropped_area", "kharif_area", "rabi_area", "zaid_area"], "annual")
    s_opt = [c for c in ["district", "aquifer_class", "class_name"] if c in s_r.columns]

    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    a = year_as_int(a_r.df())
    years = sorted(a["year"].unique().to_list())
    targets = [y for y in (args.year - 1, args.year) if y in years]
    if not targets:
        sys.exit(f"Neither {args.year - 1} nor {args.year} in data years {years}")
    b0, b1 = args.baseline or (min(targets) - 5, min(targets) - 1)
    b0 = max(b0, years[0])
    print(f"{args.basin}: {static.height:,} MWS | data years {years[0]}-{years[-1]} | "
          f"targets {targets} | baseline {b0}-{b1}")

    a = a.with_columns((pl.col("runoff") / pl.col("precipitation")).alias("runoff_ratio"),
                       (pl.col("delta_g") / pl.col("precipitation")).alias("recharge_ratio"))
    if {"kharif_area", "zaid_area"} <= set(opt):
        a = a.with_columns((pl.col("zaid_area") / pl.col("kharif_area")).alias("zaid_sw_retention"))
    if {"kharif_area", "rabi_area"} <= set(opt):
        a = a.with_columns((pl.col("rabi_area") / pl.col("kharif_area")).alias("rabi_sw_retention"))

    vars_ = ["precipitation", "et", "runoff", "delta_g", "runoff_ratio", "recharge_ratio"] + \
        [c for c in ["precipitation_kharif", "monsoon_onset", "dry_spell", "moderate", "severe",
                     "cropping_intensity", "doubly_cropped_area", "single_non_kharif_cropped_area",
                     "rabi_sw_retention", "zaid_sw_retention"] if c in a.columns]
    # monsoon_onset may be a date: convert to day-of-year so it can be compared
    if "monsoon_onset" in a.columns and a.schema["monsoon_onset"] in (pl.Date, pl.Datetime):
        a = a.with_columns(pl.col("monsoon_onset").dt.ordinal_day())
    elif "monsoon_onset" in a.columns and a.schema["monsoon_onset"] in (pl.Utf8, pl.String):
        a = a.with_columns(pl.col("monsoon_onset").str.to_date(strict=False).dt.ordinal_day())

    base = a.filter(pl.col("year").is_between(b0, b1)).group_by("mws_id").agg(
        *[pl.col(v).mean().alias(f"{v}_base") for v in vars_],
        *[pl.col(v).std().alias(f"{v}_sd") for v in vars_],
    )

    for ty in targets:
        print("\n" + "=" * 90 + f"\nAGRICULTURAL YEAR LABEL {ty} vs baseline {b0}-{b1}\n" + "=" * 90)
        t = a.filter(pl.col("year") == ty).join(base, on="mws_id", how="inner")
        t = t.with_columns(
            ((pl.col("precipitation") / pl.col("precipitation_base") - 1).abs() <= 0.15).alias("normal_rain"))
        print(f"MWS with normal rainfall (within +-15% of own baseline): {t['normal_rain'].sum()} of {t.height} "
              f"({t['normal_rain'].mean():.0%})")

        # H1-H5: median change vs baseline, for all MWS and for normal-rain MWS
        rows = []
        for v in vars_:
            for grp, sub in [("all", t), ("normal_rain", t.filter(pl.col("normal_rain")))]:
                d = (sub[v] - sub[f"{v}_base"]).drop_nulls()
                z = ((sub[v] - sub[f"{v}_base"]) / sub[f"{v}_sd"]).drop_nulls().drop_nans()
                rows.append({"variable": v, "group": grp, "median_target": sub[v].median(),
                             "median_baseline": sub[f"{v}_base"].median(), "median_change": d.median(),
                             "median_z": z.median(), "share_mws_increase": (d > 0).mean()})
        print(pl.DataFrame(rows).pivot(on="group", index="variable",
                                       values=["median_change", "median_z", "share_mws_increase"]))

        # Key test for "normal rain, less water": recharge in normal-rain MWS
        nr = t.filter(pl.col("normal_rain"))
        if nr.height:
            share_low = ((nr["delta_g"] - nr["delta_g_base"]) < -nr["delta_g_sd"].fill_null(0)).mean()
            print(f"\nNormal-rain MWS whose delta_g was more than 1 SD below baseline: {share_low:.0%}")
            corr_cols = [c for c in ["runoff_ratio", "et", "cropping_intensity", "single_non_kharif_cropped_area",
                                     "dry_spell", "monsoon_onset", "zaid_sw_retention"] if c in nr.columns]
            print("Spearman, across normal-rain MWS, of (change in delta_g) with (change in driver):")
            dd = nr.with_columns((pl.col("delta_g") - pl.col("delta_g_base")).alias("d_dG"),
                                 *[(pl.col(c) - pl.col(f"{c}_base")).alias(f"d_{c}") for c in corr_cols])
            for c in corr_cols:
                x = dd.select(pl.col("d_dG").rank(), pl.col(f"d_{c}").rank()).drop_nulls().drop_nans()
                if x.height >= 20:
                    r = np.corrcoef(x["d_dG"].to_numpy(), x[f"d_{c}"].to_numpy())[0, 1]
                    print(f"  d_{c:32s} rho={r:+.3f} (n={x.height})")

    # H4 carry-over: storage trajectory (area-weighted basin mean of welldepth relative to baseline start)
    print("\n" + "=" * 90 + "\nH4. Groundwater storage trajectory (basin, area-weighted)\n" + "=" * 90)
    ww = a.join(static.select("mws_id", "area_ha"), on="mws_id").group_by("year").agg(
        *[((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").sum()).alias(c)
          for c in ["precipitation", "delta_g", "welldepth"]]).sort("year")
    print(ww)

    # CoRE Lens anomaly scores: delta_g in target years vs each MWS's own baseline (robust MAD)
    an = a_r.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                           baseline=(b0, b1), target_years=(min(targets), max(targets)), threshold=2.0).df()
    if "anomaly_score" in an.columns:
        an = year_as_int(an) if "year" in an.columns else an
        print("\nCoRE Lens MAD anomaly of delta_g (score <= -2 = unusually low recharge):")
        print(an.group_by(*(["year"] if "year" in an.columns else [])).agg(
            pl.len().alias("n"), (pl.col("anomaly_score") <= -2).mean().alias("share_strong_negative"),
            pl.col("anomaly_score").median()))

    # H1 timing: monthly rainfall, ET and soil moisture around the target years vs baseline months
    sub_cols = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub_r.columns]
    if sub_cols and "sub_annual_date" in sub_r.columns:
        print("\n" + "=" * 90 + "\nH1. Monthly timing: basin mean per month, target window vs baseline\n" + "=" * 90)
        ym = sub_r.aggregate(*[pl.col(c).sum() if c != "soil_moisture" else pl.col(c).mean() for c in sub_cols],
                             by="year_month").df()
        ycol = "year_month"
        if ym.schema[ycol] in (pl.Utf8, pl.String):
            ym = ym.with_columns(pl.col(ycol).str.to_date("%Y-%m", strict=False).alias("ym_date"))
        else:
            ym = ym.with_columns(pl.col(ycol).cast(pl.Date, strict=False).alias("ym_date"))
        ym = ym.with_columns(pl.col("ym_date").dt.year().alias("cal_year"), pl.col("ym_date").dt.month().alias("month"))
        basin_m = ym.group_by("cal_year", "month").agg(*[pl.col(c).mean() for c in sub_cols])
        clim = basin_m.filter(pl.col("cal_year").is_between(b0, b1 + 1)).group_by("month") \
            .agg(*[pl.col(c).mean().alias(f"{c}_clim") for c in sub_cols])
        win = basin_m.filter(pl.col("cal_year").is_between(min(targets), max(targets) + 1)) \
            .join(clim, on="month").sort("cal_year", "month")
        win = win.with_columns(*[(pl.col(c) - pl.col(f"{c}_clim")).alias(f"{c}_anom") for c in sub_cols])
        print(win.select("cal_year", "month", *sub_cols, *[f"{c}_anom" for c in sub_cols]))
        print("(Look for: post-monsoon rain deficit (Sep-Nov), high ET in Jan-May, soil moisture falling earlier.)")


if __name__ == "__main__":
    main()
```

For each candidate year label, the pivot table shows how each variable differed from each MWS's own baseline (median change, median z-score, share of MWS that increased), for all MWS and for MWS with normal rainfall.
The explanation is supported if, in normal-rain MWS, delta_g (recharge) was clearly below baseline while runoff_ratio, ET, dry spells, late monsoon onset or dry-season cropping rose; the Spearman list shows which drivers go with the recharge drop.
The H4 table shows whether storage was already low going into the year (carry-over from earlier years); the monthly anomaly table checks whether rain came at the wrong time (e.g. a weak post-monsoon followed by high dry-season ET).
Agricultural-year labels matter: wells drying in Mar-Jun 2022 belong to the year that started in 2021, so read both blocks.
