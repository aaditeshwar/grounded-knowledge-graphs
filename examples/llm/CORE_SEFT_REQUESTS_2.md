# core-seft: yearly series on the year grain (follow-up to 0.5.4)

## Request

Put every variable in `knowledge/variables.json` with `series: true` on `table(..., grain="year")` as its own column. Use the variable id as the column name, and give it its label and unit in `schema(..., grain="year")`.

Today the year grain has the raw dataset fields (`ci.single_cropped_area`, `ci.doubly_cropped_area`, …) but not the series SEFT derives from them:

| id | Definition (`variables.json`) | Label | Unit |
|---|---|---|---|
| `crop_ts` | `ci.single_cropped_area + ci.doubly_cropped_area + ci.triply_cropped_area` | Net cropped area (series) | ha |
| `irr_ts` | `ci.single_non_kharif_cropped_area + ci.doubly_cropped_area + ci.triply_cropped_area` | Area cropped outside kharif (series) | ha |
| `dbl_ts` | `ci.doubly_cropped_area + ci.triply_cropped_area` | Double+triple cropped area (series) | ha |

## Why

- **Seven KG indicators are built from these series:** `f_crop`, `irr_share`, `double_share`, `rabi_only_share`, `rainfed_share`, `crop_slope_pp` and `double_slope_pp`. They are already columns on the entity grain. A question about a particular year (did area cropped outside kharif rise in 2021?) needs the series itself. Without it, generated code has to re-derive the sum from `ci.*` columns, which is one more place to get it wrong.
- **`irr_ts` is not irrigated area.** It is the area cropped outside kharif. Its label in the schema is what stops a model from reading the name as irrigation.
- **One rule for consumers.** "Every series variable is on the year grain" can then hold without exceptions, so the KG side needs no list of missing series.

## Details

- **Values:** the same values SEFT already computes for `data(detail=True)` (`crop_ts`, `irr_ts`, `dbl_ts` are there today), aligned with `year`.
- **Schema fields:**
  - `group`: the variable's group (`cropping`);
  - `expr`: the definition above;
  - `source`: `knowledge/variables.json`.
- **`nrega_present`:** it is marked `series: true` but is a 0/1 flag for whether NREGA data exists. Either mark it `series: false`, or keep it off the year grain. A flag that is constant across years adds a column without information.
- **Tests:** extend `tests/test_tables.py`:
  - every `series: true` variable, except any deliberately excluded, is a column of the year grain;
  - its values equal the sum of its `ci.*` parts.
