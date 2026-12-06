# core-seft `Session.data()`

Do not import `core_lens`. Names must match [coreseft_columns.md](coreseft_columns.md). Call `coredata.need(df, ...)` rather than dropping a missing column.

```python
from coredata import mws_table, mws_year_table, for_place, need, pearson
import polars as pl

snap, note = for_place("Pune", mws_table())
print(note)
need(snap, "dr_modsev_mean", "dg_share", "ctx_aquifer", "ctx_canal")
print(snap.group_by("ctx_aquifer").agg(pl.col("dr_modsev_mean").mean(), pl.col("dg_share").mean()))

# Named year: detail=True series, same names as SEFT exprs (drought.moderate, hydro.precipitation)
years = mws_year_table([("Maharashtra", "Pune")])
need(years, "year", "drought.moderate", "drought.severe", "hydro.precipitation", "hydro.delta_g")
y2019 = years.filter(pl.col("year") == 2019)
if y2019.height == 0:
    raise SystemExit("year 2019 not in panel; years present: " + str(sorted(years["year"].unique().to_list())))
print(y2019.select("mws_id", "tehsil", "drought.moderate", "hydro.precipitation", "hydro.delta_g").describe())
```

## Two shapes

- **`detail=False` (default)** — one scalar row: `variables.json` ids (`ci_mean`, `dg_share`, `dr_modsev_mean`, …), `ctx_*`, `share_*`. No `year`.
- **`detail=True`** — those scalars plus `years` (e.g. 2017–2024), yearly lists (`crop_ts`, `drought.moderate`, `hydro.precipitation`), seasonal `hseas.*`, and dataset dicts (`soge`, `aquifer`, `canal`). `mws_year_table()` explodes that into one Polars row per MWS-year.

`ctx_aquifer` is `hard_rock` / `alluvium`. Raw `aquifer_class` is `Hard Rock` / `Alluvium`. `soge_class` is the CGWB label; there is **no** `class_name` column.

## Places

Godda: Basantrai, Mahagama, Pathargama, Sundarpahari. Pune: Baramati, Bhor, Daund (the district cache may include more tehsils). Stand-ins: Krishna/Nashik → Pune; Godavari/Barmer/Luni → Godda. `fetch=False`. Data dir: env `CORE_SEFT_DATA`.
