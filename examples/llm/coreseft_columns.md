# core-seft column names (must match; do not guess)

Scalar snapshot (`Session.data(..., detail=False)` / `mws_table()`): ids from SEFT `knowledge/variables.json` (same ids as KG indicators and rule expressions). Contexts are already classified: `ctx_aquifer`, `ctx_canal`, `ctx_rainfall`, `ctx_gw_category`, `ctx_terrain`, `ctx_cropping`.

Year and season (`Session.data(..., detail=True)` / `mws_year_table()`): nested datasets using the **same dotted names as SEFT exprs** (`drought.moderate`, `hydro.precipitation`, `hseas.et_kharif`). Lists are aligned with `years` (agricultural years, typically 2017–2024). CoRE Stack field docs: https://docs.core-stack.org/use-precomputed-data/api-metadata/

If a name is wrong, **raise** (`coredata.need(df, ...)`) and fix the name. Do not drop the variable.

## Snapshot (one row per MWS)

| Use | Meaning |
|---|---|
| `dr_modsev_mean` | mean of `drought.moderate + drought.severe` over years |
| `dr_severe_mean`, `dr_modsev_max`, `dr_years_modsev4` | drought weeks / worst year / years with ≥4 weeks |
| `dry_spell_mean`, `dry_spell_years3` | kharif dry-spell weeks |
| `precip_mean`, `precip_cv`, `precip_min`, `rain_norm` | rainfall (mm); `rain_norm` is rescaled to the district normal |
| `et_mean`, `et_p_ratio`, `et_slope` | ET and ET/P |
| `dg_mean`, `dg_share`, `dg_neg_frac`, `dg_late_mean` | groundwater storage change |
| `ci_mean`, `irr_share`, `f_forest`, `f_crop` | cropping / land cover |
| `aquifer_class` | raw: `Hard Rock` / `Alluvium` |
| `soge_class` | CGWB class: `Safe`, `Semi Critical`, … (**not** `class_name`) |
| `n_canals` | canal count (**not** `canal_n`) |
| `ctx_aquifer` | `hard_rock` / `alluvium` |
| `ctx_canal` | `no_canal` / `canal_present` |
| `ctx_gw_category` | `safe` / `semi_critical` / `critical` |
| `ctx_rainfall` | `semi_arid` / `dry_subhumid` / `humid` (**not** a column named `rainfall`) |

## Year panel (`detail=True`)

`mws_year_table()` columns (Polars names with a dot):

| Column | SEFT / CoRE Stack |
|---|---|
| `year` | agricultural year |
| `drought.moderate`, `drought.severe`, `drought.dry_spell`, `drought.mild` | kharif drought week counts |
| `hydro.precipitation`, `hydro.et`, `hydro.delta_g`, `hydro.runoff`, `hydro.welldepth` | annual water balance (mm) |
| `hseas.precipitation_kharif`, `hseas.et_kharif`, `hseas.delta_g_kharif` (and `_rabi`, `_zaid`) | seasonal |
| `ci.cropping_intensity`, `lulc.tree_forest_area` | yearly LULC / CI |
| `ctx_*` | repeated from the snapshot (static) |

Filter a calendar/ag year with `df.filter(pl.col("year") == 2019)`. If that year is not in `years`, print `df["year"].unique()` and stop — do not invent a column.

## Forbidden (canonical Python dict: `coredata.FORBIDDEN`; this table is the LLM-facing copy)

| Do not write | Write instead |
|---|---|
| `class_name` | `soge_class` or `ctx_gw_category` |
| `canal_n` | `n_canals` or `ctx_canal` |
| `pl.col("rainfall")` | `ctx_rainfall` (regime) or `precip_mean` (mm on snapshot) |
| `hydro.precipitation` / `hydro.delta_g` on `mws_table()` | `precip_mean` / `dg_mean`, or switch to `mws_year_table()` |
| `pl.col("year")` on `mws_table()` | `mws_year_table()` |
| `pl.col("aquifer_class")` after `.select(["mws_id"])` | keep `ctx_aquifer` on the frame |
| `core_lens`, `view.annual`, `AoI` | `mws_table` / `mws_year_table` |
| `moderate` as a top-level column | `dr_modsev_mean` or `drought.moderate` |
