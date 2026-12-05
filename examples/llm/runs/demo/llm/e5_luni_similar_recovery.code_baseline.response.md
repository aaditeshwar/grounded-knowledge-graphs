```python
"""
Luni basin restoration planning: find micro-watersheds (MWS) in OTHER basins that look like Luni MWS
(terrain + hydro-climate) and whose groundwater has recovered, then show what interventions they had.

Approach
1. Build one feature profile per MWS:
   terrain shares (plain, slopy, hill_slope, ridge as % of area), mean precipitation, ET/P, runoff/P,
   aquifer class (used as an exact-match filter, not a distance term).
2. Target profile = the median Luni MWS (or one MWS given with --target-mws).
3. Recovery in candidate MWS = rising groundwater storage in the recent period:
   OLS slope of welldepth over the recent years > 0 AND mean delta_g in the recent period
   higher than in the earlier period.
4. Similarity = Euclidean distance on z-scored features (z-scores computed over all MWS loaded).
   CoRE Lens' stats.similarity works within one Result, and the candidates come from several AoIs,
   so the distance is computed in Polars with the same logic.
5. For the closest recovered MWS, print NREGA works (counts per category) next to the Luni median.

Assumptions
- welldepth is cumulative delta_g (mm); a positive slope = groundwater storage rising (recovery).
- Candidate basins are a list of semi-arid/arid basins (editable with --basins).
- Year column is an agricultural-year label castable to its start year.
- NREGA columns are counts of works; they show what was done, not that it caused the recovery.
"""
import argparse
import sys

import numpy as np
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

DEFAULT_BASINS = ["Mahi", "Sabarmati", "Banas", "Chambal", "Narmada", "Tapi", "Godavari",
                  "Krishna", "Pennar", "Cauvery", "Kutch and Saurashtra"]
TERRAIN = ["plain_area", "slopy_area", "hill_slope_area", "ridge_area"]
HYDRO = ["precipitation", "et", "runoff", "delta_g", "welldepth"]
NREGA = ["soil_and_water_conservation", "irrigation_on_farms", "land_restoration", "plantations",
         "community_assets", "other_farm_works", "off_farm_livelihood_assets"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def load_basin(data_root, basin, recent_from):
    """One row per MWS with features, recovery indicators and NREGA totals."""
    view = AoI(data_root, basin_name=basin).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha"] + TERRAIN, f"{basin} static")
    require(a_r.columns, ["mws_id", "year"] + HYDRO, f"{basin} annual")
    s_cols = ["mws_id", "area_ha", "district"] + TERRAIN + [c for c in ["aquifer_class", "terrain_description"]
                                                             if c in s_r.columns]
    s = s_r.df().select([c for c in s_cols if c in s_r.columns]).with_columns(pl.lit(basin).alias("basin"))
    s = s.with_columns([(100 * pl.col(c) / pl.col("area_ha")).alias(c.replace("_area", "_pct")) for c in TERRAIN])

    nrega = [c for c in NREGA if c in a_r.columns]
    a = year_as_int(a_r.df())
    recent = pl.col("year") >= recent_from

    def slope(col):
        # OLS slope of col on year within the recent period, per MWS
        x, y = pl.col("year").filter(recent).cast(pl.Float64), pl.col(col).filter(recent)
        return ((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum()

    agg = a.group_by("mws_id").agg(
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("et").mean() / pl.col("precipitation").mean()).alias("ET_over_P"),
        (pl.col("runoff").mean() / pl.col("precipitation").mean()).alias("Q_over_P"),
        pl.col("delta_g").filter(~recent).mean().alias("dG_early_mm"),
        pl.col("delta_g").filter(recent).mean().alias("dG_recent_mm"),
        slope("welldepth").alias("welldepth_slope_recent"),
        *[pl.col(c).sum().alias(c) for c in nrega],
    )
    return s.join(agg, on="mws_id", how="inner")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--target-basin", default="Luni")
    ap.add_argument("--target-mws", default=None, help="match one Luni MWS instead of the Luni median")
    ap.add_argument("--basins", nargs="+", default=DEFAULT_BASINS)
    ap.add_argument("--recent-from", type=int, default=2018, help="first year of the 'recent' period")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    luni = load_basin(args.data, args.target_basin, args.recent_from)
    others = []
    for b in args.basins:
        if b == args.target_basin:
            continue
        try:
            others.append(load_basin(args.data, b, args.recent_from))
            print(f"loaded {b}: {others[-1].height:,} MWS")
        except SystemExit as e:
            print(f"skip {b}: {e}")
        except Exception as e:  # basin not in the data root, etc.
            print(f"skip {b}: {type(e).__name__}: {e}")
    if not others:
        sys.exit("No candidate basins could be loaded.")
    cand = pl.concat(others, how="diagonal_relaxed")
    allm = pl.concat([luni, cand], how="diagonal_relaxed")

    feats = [c.replace("_area", "_pct") for c in TERRAIN] + ["P_mm", "ET_over_P", "Q_over_P"]
    mu = {f: allm[f].mean() for f in feats}
    sd = {f: allm[f].std() or 1.0 for f in feats}

    # --- Target profile -------------------------------------------------------------------------
    if args.target_mws:
        tgt = luni.filter(pl.col("mws_id") == args.target_mws)
        if tgt.height == 0:
            sys.exit(f"{args.target_mws} not found in {args.target_basin}")
        target = {f: tgt[f][0] for f in feats}
        tgt_aq = tgt["aquifer_class"][0] if "aquifer_class" in tgt.columns else None
    else:
        target = {f: luni[f].median() for f in feats}
        tgt_aq = (luni["aquifer_class"].mode()[0] if "aquifer_class" in luni.columns else None)
    print(f"\nTarget ({args.target_mws or args.target_basin + ' median'}), aquifer class = {tgt_aq}")
    print(pl.DataFrame({"feature": feats, "target": [target[f] for f in feats],
                        "luni_p25": [luni[f].quantile(0.25) for f in feats],
                        "luni_p75": [luni[f].quantile(0.75) for f in feats]}))
    print(f"Luni: {luni.height:,} MWS; share with rising groundwater (recent slope>0): "
          f"{(luni['welldepth_slope_recent'] > 0).mean():.2f}")

    # --- Recovered candidates ---------------------------------------------------------------
    rec = cand.filter((pl.col("welldepth_slope_recent") > 0) & (pl.col("dG_recent_mm") > pl.col("dG_early_mm")))
    if tgt_aq is not None and "aquifer_class" in rec.columns:
        rec = rec.filter(pl.col("aquifer_class") == tgt_aq)
    print(f"\nCandidates with groundwater recovery (and same aquifer class): {rec.height:,} of {cand.height:,}")

    dist = sum(((pl.col(f) - mu[f]) / sd[f] - (target[f] - mu[f]) / sd[f]) ** 2 for f in feats).sqrt()
    ranked = rec.drop_nulls(subset=feats).with_columns(dist.alias("distance")).sort("distance").head(args.top)
    ranked = ranked.with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)
    print(f"\n=== Top {args.top} similar MWS with groundwater recovery (smaller distance = more similar) ===")
    print(ranked.select("rank", "mws_id", "basin", "district", "distance", *feats,
                        "dG_early_mm", "dG_recent_mm", "welldepth_slope_recent"))

    nrega = [c for c in NREGA if c in ranked.columns]
    if nrega:
        print("\n=== NREGA works in these MWS (total over all years) vs Luni median MWS ===")
        print(ranked.select("rank", "mws_id", "basin", *nrega))
        comp = pl.DataFrame({
            "work": nrega,
            "matched_recovered_median": [ranked[c].median() for c in nrega],
            "luni_median": [luni[c].median() for c in nrega],
            "all_recovered_median": [rec[c].median() for c in nrega],
            "non_recovered_median": [cand.join(rec.select("mws_id"), on="mws_id", how="anti")[c].median() for c in nrega],
        })
        print(comp)
    print("\nBasin mix of the top matches:")
    print(ranked.group_by("basin").agg(pl.len().alias("n")).sort("n", descending=True))


if __name__ == "__main__":
    main()
```

The first table is the Luni target profile (terrain shares, rainfall, ET/P, runoff/P) with the Luni interquartile range, so you can see how typical the target is.
The ranked table lists MWS in other basins with the same aquifer class and rising groundwater since --recent-from; distance is in standard-deviation units (below about 1 is a close match).
dG_early vs dG_recent and welldepth_slope_recent show how strong each recovery is; check these against rainfall, since a wetter recent period alone can explain it.
The NREGA table shows which kinds of works (soil and water conservation, land restoration, etc.) are over-represented in recovered matches compared with Luni and with non-recovered MWS; these are leads for field visits, not proof of cause.
Change --target-mws to match a specific Luni project site instead of the basin median.
