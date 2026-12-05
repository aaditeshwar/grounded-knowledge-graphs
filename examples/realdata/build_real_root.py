"""Build a CoRE Lens-style data root from the REAL CoRE Stack tehsil data cached in the SEFT repository.

The SEFT repository (github.com/aaditeshwar/social-ecological-functional-types, commit a77407d) keeps
CoRE Stack's tehsil datasets for seven example tehsils under data/raw/: Baramati, Bhor and Daund
(Pune, Maharashtra; Bhima sub-basin of the Krishna) and Basantrai, Mahagama, Pathargama and
Sundarpahari (Godda, Jharkhand; Ganga basin). This script reads them with SEFT's own loader and writes

    <out>/mws/static/part-0.parquet       one row per micro-watershed
    <out>/mws/annual/part-0.parquet       one row per micro-watershed and agricultural year (2017-2024)
    <out>/mws/sub-annual/part-0.parquet   seasonal totals (kharif, rabi, zaid) as dated rows

What is real and what is not:
  - values are CoRE Stack's, as cached by SEFT on 1 Dec 2026;
  - column names follow examples/columns.json (first candidate; a prefixed candidate where several
    datasets share a field name, e.g. canal_n), which is what the code prompts listed. CoRE Lens's own
    build (cs-geodata) may name them differently: see CORE_LENS_ISSUES.md, I9;
  - delta_g is recomputed as precipitation - et - runoff (the source column has known errors);
  - sub-annual rows are seasonal totals, not fortnights, dated at mid-season (kharif 15 Aug of the
    year, rabi 15 Dec, zaid 15 Apr of the next year); there is no soil moisture;
  - rain_factor rescales precipitation to SEFT's district rainfall normal (Godda 1530 mm; Pune has none, so 1);
  - a micro-watershed that crosses a tehsil boundary appears in both tehsil files; it is kept once, under the first;
  - geometries are placeholders (a small square per micro-watershed), so spatial operations are meaningless;
  - village-level datasets (Antyodaya, facilities, census) are not included.

    python build_real_root.py --seft /path/to/seft --out /tmp/core-real
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from datetime import date

import numpy as np
import polars as pl
import shapely.geometry as sg
import shapely.wkb as swkb

HERE = pathlib.Path(__file__).resolve().parent
TEHSILS = [("maharashtra", "pune", "baramati", "Krishna"), ("maharashtra", "pune", "bhor", "Krishna"),
           ("maharashtra", "pune", "daund", "Krishna"), ("jharkhand", "godda", "basantrai", "Ganga"),
           ("jharkhand", "godda", "mahagama", "Ganga"), ("jharkhand", "godda", "pathargama", "Ganga"),
           ("jharkhand", "godda", "sundarpahari", "Ganga")]
SEASON_DATES = {"kharif": (0, 8, 15), "rabi": (0, 12, 15), "zaid": (1, 4, 15)}


def column_names() -> dict[str, tuple[str, str]]:
    """CoRE Stack field -> (column name, resolution), as listed in the code prompts."""
    cols = {f: v for f, v in json.loads((HERE.parent / "columns.json").read_text())["fields"].items() if "." in f}
    first = [v["candidates"][0] for v in cols.values()]
    out = {}
    for f, v in cols.items():
        name = v["candidates"][0]
        if first.count(name) > 1 and len(v["candidates"]) > 1:
            name = v["candidates"][1]
        out[f] = (name, v.get("resolution", "static"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seft", required=True, help="path to a checkout of the SEFT repository")
    ap.add_argument("--out", default="/tmp/core-real")
    a = ap.parse_args()
    sys.path.insert(0, a.seft)
    from seft.load import YEARS, load_tehsil_bio  # noqa: E402

    years = [int(y) for y in YEARS]
    names = column_names()
    static_rows, annual_rows, sub_rows = [], [], []
    k, seen = 0, set()
    for state, district, tehsil, basin in TEHSILS:
        recs = load_tehsil_bio(state, district, tehsil)
        for uid, r in recs.items():
            if uid in seen:          # a micro-watershed crossing a tehsil boundary is in both tehsil files: keep the first
                continue
            seen.add(uid)
            k += 1
            x, y = 70 + (k % 40) * 0.02, 15 + (k // 40) * 0.02
            srow = {"mws_id": uid, "state": state.title(), "district": district.title(), "tehsil": tehsil.title(),
                    "basin_name": basin, "area_ha": float(r.get("area") or np.nan),
                    "geometry": swkb.dumps(sg.box(x, y, x + 0.015, y + 0.015))}
            arows = [{"mws_id": uid, "year": yr} for yr in years]
            for field, (col, res) in names.items():
                ds, f = field.split(".", 1)
                v = r.get(ds, {}).get(f) if isinstance(r.get(ds), dict) else None
                if v is None:
                    continue
                if isinstance(v, (np.ndarray, list)) and len(v) == len(years):
                    for i, row in enumerate(arows):
                        x_ = v[i]
                        row[col] = None if x_ is None or (isinstance(x_, float) and np.isnan(x_)) else (x_.item() if hasattr(x_, "item") else x_)
                elif res == "annual" and f == "fire_count_per_year":
                    for row in arows:
                        row[col] = float(v)                       # a per-year mean in the source: same in every year
                elif res == "static" and not isinstance(v, (np.ndarray, list)):
                    srow[col] = v.item() if hasattr(v, "item") else v
            for row in arows:                                     # delta_g = P - ET - runoff (source column unreliable)
                if all(row.get(c) is not None for c in ("precipitation", "et", "runoff")):
                    row["delta_g"] = row["precipitation"] - row["et"] - row["runoff"]
            hs = r.get("hseas", {})
            for i, yr in enumerate(years):
                for season, (dy, m, d) in SEASON_DATES.items():
                    rec = {"mws_id": uid, "sub_annual_date": date(yr + dy, m, d)}
                    for var in ("precipitation", "et", "runoff"):
                        s = hs.get(f"{var}_{season}") if isinstance(hs, dict) else None
                        rec[var] = float(s[i]) if s is not None and len(s) == len(years) and s[i] is not None else None
                    if all(rec[v] is not None for v in ("precipitation", "et", "runoff")):
                        rec["delta_g"] = rec["precipitation"] - rec["et"] - rec["runoff"]
                    sub_rows.append(rec)
            static_rows.append(srow)
            annual_rows.extend(arows)
    # rain_factor rescales CoRE precipitation to the district rainfall normal, as SEFT does (rain_norm = precip_mean * rain_factor)
    normals = json.loads((pathlib.Path(a.seft) / "knowledge" / "contexts.json").read_text()).get("rainfall_normals", {})
    pm = pl.DataFrame(annual_rows).group_by("mws_id").agg(pl.col("precipitation").mean().alias("pm"))
    sd = pl.DataFrame([{k: r[k] for k in ("mws_id", "district")} for r in static_rows]).join(pm, on="mws_id")
    for dist, g in sd.group_by("district"):
        med, n = g["pm"].median(), (normals.get(dist[0]) or {}).get("mm")
        f = (n / med) if (n and med) else 1.0
        for r in static_rows:
            if r["district"] == dist[0]:
                r["rain_factor"] = round(f, 3)
        print(f"rain_factor {dist[0]}: {f:.3f}" + ("" if n else " (no district normal in SEFT; left at 1)"))
    out = pathlib.Path(a.out)
    for sub, rows in (("mws/static", static_rows), ("mws/annual", annual_rows), ("mws/sub-annual", sub_rows)):
        d = out / sub
        d.mkdir(parents=True, exist_ok=True)
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(d / "part-0.parquet")
    (out / "README.txt").write_text(__doc__)
    print(f"real data in {out}: {len(static_rows)} micro-watersheds in {len(TEHSILS)} tehsils, {len(annual_rows)} annual rows, "
          f"{len(sub_rows)} seasonal rows")


if __name__ == "__main__":
    main()
