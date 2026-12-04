"""Write a small SYNTHETIC CoRE Lens data root so the examples can be run end to end.

The values are random and mean nothing: this only checks that the code runs, that every
KG indicator compiles, and that the column map is complete. Column names are the first
candidate of each field in ../columns.json.

    python make_synthetic_data.py /tmp/corelens-synthetic
"""
import json
import pathlib
import random
import sys
from datetime import date

import polars as pl
import shapely.geometry as sg
import shapely.wkb as swkb

random.seed(7)
HERE = pathlib.Path(__file__).resolve().parent
cols = json.loads((HERE.parent / "columns.json").read_text())
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/corelens-synthetic")

PLACES = [("Maharashtra", "Nashik", "Godavari", ["Sinnar", "Niphad", "Yeola"]),
          ("Karnataka", "Raichur", "Krishna", ["Sindhanur", "Manvi"]),
          ("Telangana", "Mahbubnagar", "Krishna", ["Jadcherla"]),
          ("Telangana", "Nizamabad", "Godavari", ["Bodhan"]),
          ("Rajasthan", "Barmer", "Luni", ["Barmer", "Balotra"]),
          ("Rajasthan", "Jodhpur", "Luni", ["Bilara"]),
          ("Karnataka", "Mandya", "Cauvery", ["Maddur"]),
          ("Gujarat", "Banaskantha", "Banas", ["Deesa"])]
YEARS = list(range(2012, 2024))
CATEG = {"aquifer.aquifer_class": ["Hard Rock", "Alluvium"],
         "soge.class_name": ["Safe", "Semi-Critical", "Critical", "Over-Exploited"],
         "terrain.terrain_description": ["plain", "undulating", "hilly"],
         "ndvi.shrub_trend": ["Decreasing", "Stable", "Increasing"]}


def val(field: str, spec: dict, i: int) -> object:
    if field in CATEG:
        return random.choice(CATEG[field])
    name = field.split(".")[-1]
    if field == "area":
        return random.uniform(800, 3000)
    if name in ("rain_factor",):
        return 1.0
    if field.startswith("terrain.") and name.endswith("_area"):
        return random.uniform(0, 60)
    if name in ("n", "n_upstream"):
        return random.choice([0, 0, 1, 2])
    if name == "delta_g":
        return random.gauss(-20, 60)
    if name == "precipitation":
        return random.uniform(350, 1400)
    if name == "et":
        return random.uniform(250, 900)
    if name == "runoff":
        return random.uniform(20, 300)
    if name == "cropping_intensity":
        return random.uniform(1.0, 2.0)
    if name in ("dry_spell", "moderate", "severe"):
        return random.choice([0, 0, 1, 2, 3, 4, 5])
    if name == "soge_dev":
        return random.uniform(30, 140)
    return random.uniform(0, 500)


static_rows, annual_rows, sub_rows = [], [], []
k = 0
for state, district, basin, tehsils in PLACES:
    for j in range(30):
        k += 1
        mid = f"{k // 1000 + 12}_{k:05d}"
        x, y = 73 + k * 0.01, 15 + (k % 50) * 0.01
        row = {"mws_id": mid, "state": state, "district": district, "basin_name": basin,
               "tehsil": random.choice(tehsils), "geometry": swkb.dumps(sg.box(x, y, x + 0.009, y + 0.009))}
        for f, spec in cols["fields"].items():
            if spec["resolution"] == "static":
                row[spec["candidates"][0]] = val(f, spec, k)
        static_rows.append(row)
        for yr in YEARS:
            a = {"mws_id": mid, "year": yr}
            for f, spec in cols["fields"].items():
                if spec["resolution"] == "annual":
                    a[spec["candidates"][0]] = val(f, spec, k)
            annual_rows.append(a)
        for yr in YEARS[-6:]:
            for m in range(1, 13):
                sub_rows.append({"mws_id": mid, "sub_annual_date": date(yr, m, 15),
                                 "precipitation": random.uniform(0, 300) if 6 <= m <= 9 else random.uniform(0, 20),
                                 "et": random.uniform(10, 90), "soil_moisture": random.uniform(5, 40)})

for sub, rows in (("mws/static", static_rows), ("mws/annual", annual_rows), ("mws/sub-annual", sub_rows)):
    d = out / sub
    d.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, infer_schema_length=None).write_parquet(d / "part-0.parquet")
print(f"synthetic data in {out}: {len(static_rows)} MWS, {len(annual_rows)} annual rows")
