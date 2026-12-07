# CoRE Lens: features we need and issues we hit

This file lists what the KG-guided examples need from CoRE Lens and what got in the way. For each item it says what `kglens.py` or an example does now, and what we will change once CoRE Lens has the feature.

- **CoRE Lens version:** commit `4593e0b` (ApoorvaKashyap/core-lens).
- **Data:** these items were written when the examples ran on synthetic CoRE Lens data. The examples now run on core-seft tables for the cached Godda and Pune tehsils (`examples/coredata.py`); items marked *verify on real data* have not all been re-checked.

| # | Need or issue | Severity | Examples affected |
|---|---|---|---|
| I1 | Public way to make a `Result` from a DataFrame, and to filter or join a `Result` | blocks clean use of `stats` on KG indicators | all |
| I2 | Join static attributes onto annual and sub-annual results | high | all |
| I3 | `aggregate(by=None)`: the docstring and the code disagree | medium (documentation) | E2 |
| I4 | Timeseries anomaly drops every entity when the annual series is short, with no warning | high | O5 |
| I5 | `change()` between periods, not only between single years | medium | O5, E3 |
| I6 | Partial correlation (`correlate` with controls) | medium | E3 |
| I7 | `similarity` with several targets, exact-match keys and a candidate set | medium | E5 |
| I8 | Stats methods that take Polars expressions as well as column names | low | all |
| I9 | Published column catalogue: CoRE Stack field to CoRE Lens column | high (correctness) | all |
| I10 | Season names and windows exposed in results | low | P5 |
| I11 | Year selection for annual data, and what the annual `year` label means | medium (correctness) | O5, E3, O3 |
| I12 | Irrigation-source shares (archetype inputs) as columns | medium | O2, O4, P5 |
| I13 | Upstream and downstream micro-watersheds on the drainage network | later | none yet |
| I14 | The bbox index file is written inside the static directory and then read back as data | high (crashes) | E2 and any bbox AoI |

## I1. A `Result` from a DataFrame, and filter or join on a `Result`

**Need.** The KG decides which indicators to compute, and they are computed per micro-watershed. The examples then want to run `stats.correlate`, `stats.test` and `stats.similarity` on those indicators, often on a subset of rows (one context class, one stratum). `Result` has no public constructor from a DataFrame, and no `filter` or `join`.

**Now.** `kg.as_result(table, like)` calls `Result(table, Resolution.STATIC, False, like.key_cols, like.entity_name, like.entity)`. That is an internal constructor, so this may break when CoRE Lens changes. Filtering means going through `.df()`, filtering in Polars, and wrapping again.

**Ask.** Any of the following:
- `Result.from_frame(df, like=result)` or `result.with_data(df)`.
- `result.filter(expr)`.
- `result.join(other, on=key)`.

**We will change.** `as_result` will call the public method. The examples will chain `filter` instead of round-tripping through `.df()`.

## I2. Static attributes on annual and sub-annual results

**Need.** Many KG indicators mix annual fields with static ones. For example, `f_forest = mean(div(lulc.tree_forest_area, area))`. Context classes (aquifer, canal, terrain) are also static and are needed on time series, so that a test can run only where an edge applies.

**Now.** `kg.indicator_table(annual.df(), static.df(), ...)` joins the two frames in Polars.

**Ask.** `annual.with_static(["aquifer_class", "area_ha", ...])`, or `aoi.mws.annual(include_static=[...])`.

**We will change.** `kglens` will compile each indicator to a Polars expression (`kg.exprs(indicators)`). The indicator table then becomes `annual.with_static(cols).aggregate(*kg.exprs(inds))`, a CoRE Lens chain from start to finish. Contexts become `result.derive("ctx_aquifer", kg.context_expr("aquifer"))`.

## I3. `aggregate(by=None)`: the docstring and the code disagree

**Issue.** The docstring says `by=None` "collapses all rows to one". The code groups by the entity key, which gives one row per micro-watershed over all years. We rely on the code's behaviour: E2 step S5 uses it for the yearly means of rainfall, ET, runoff and storage change.

**Ask.** Confirm that per-entity aggregation is the intended behaviour and fix the docstring. If one row for the whole AoI is also wanted, add `by="all"`.

**We will change.** Nothing, if per-entity is confirmed. Otherwise E2 will use the new grouping.

## I4. Anomaly on short annual series

**Issue.** `stats.anomaly(mode="timeseries")` needs at least 8 baseline observations per entity for MAD, z-score, IQR, percentile and CUSUM, and 24 for STL (`_MIN_OBS`). CoRE Stack's annual series are about 7 to 8 years long, so a 2015-20 baseline has 6 years.
- Every micro-watershed is dropped.
- The result is empty.
- The only sign is `metadata["n_entities_dropped"]`.

**Now.** O5 calls CoRE Lens first. If the result is empty, it prints a `[CoRE Lens]` line and computes the same MAD score in Polars.

**Ask.**
- A `min_obs` argument.
- A warning, or an error, when every entity is dropped.
- A documented minimum for annual data.

**We will change.** Remove O5's fallback and pass `min_obs=5`.

## I5. `change()` between periods

**Need.** "Compared with its own 2015-20 baseline" and "2013-17 against 2018-22" compare the means of two periods for each entity. `change(column, from_period, to_period)` takes single years. `test(periods=...)` compares periods, but pooled across entities.

**Now.** O5 uses anomaly scores. E3 computes each window's indicators separately and uses `change(method=TREND)` over the decade.

**Ask.** `change(column, from_period=(2015, 2020), to_period=(2021, 2021), method=ABSOLUTE | PERCENTAGE)`, giving one row per entity.

**We will change.** E3's window comparison and O5's baseline comparison will use it.

## I6. Partial correlation

**Need.** The KG gives each edge's confounders: the other edges into the same concept, such as cropping intensity on storage through extraction (e006, e007). Testing an edge should control for them.

**Now.** E3 removes the controls' rank effect inside each stratum (`residual_ranks`) and then calls `correlate(group_by="stratum")` on the residuals.

**Ask.** `correlate(columns, controls=[...], group_by=...)`, as a partial Pearson or Spearman correlation.

**We will change.** Drop `residual_ranks`, and pass the controls taken from `kg.upstream(...)`.

## I7. Similarity with several targets, match keys and candidates

**Need.** In E5, the KG says which contexts must match exactly: the dimensions that switch edges on or off (aquifer and canal), plus terrain. Distance is then measured on the continuous drivers. There are about 60 targets, and the candidates are a filtered set (recovered micro-watersheds in other basins).

**Now.** For each target, E5 filters its stratum, adds the target row, wraps the frame with `as_result` and calls `similarity(target, ..., top_n=3)`. That is one call per target. Standardisation is done beforehand.

**Ask.** `similarity(targets=[...], columns=..., match_on=["ctx_aquifer", ...], candidates=expr, standardise=True, top_n=3)`, returning `target | match | score | rank`.

**We will change.** E5 becomes one call.

## I8. Expressions in stats methods

**Need.** Some quantities exist only as expressions, for example storage change per unit rainfall.

**Now.** We add them as columns first, with `derive` or in Polars.

**Ask.** Let `columns` accept `pl.Expr` with an alias.

**We will change.** This is minor; it would shorten the code.

## I9. Column catalogue

**Issue.** The KG's indicator registry uses CoRE Stack field names such as `hydro.delta_g` and `lulc.tree_forest_area`. CoRE Lens columns appear to drop the dataset prefix (`delta_g`, `tree_forest_area`). `examples/columns.json` maps 168 fields to *candidate* names. They are all unconfirmed.

Dropping prefixes risks collisions. For example, a canal count and an NREGA works count could both be called `n`. *Verify on real data.*

**Ask.** A published catalogue: CoRE Stack layer and field, CoRE Lens column, unit, resolution (static, annual or sub-annual) and years covered. Ideally CoRE Lens could load it, so that `result.column_for("hydro.delta_g")` works.

**We will change.**
- Generate `columns.json` from the catalogue, or drop it.
- Make `kg.field_column` use the catalogue.
- Fail on load when an indicator's field is missing, rather than at run time.

## I10. Season names and windows

**Issue.** CoRE Lens calls the summer season `zaid` and sets its window in the AoI's season config (zaid 1 March to 31 May). SEFT and the KG say *summer*. The months used are not visible in the result.

**Now.** P5 maps `zaid` to summer.

**Ask.** Put the season windows in `Result.metadata`, or expose a `season_config`.

**We will change.** P5 cites the months it used. The KG could record which season each condition refers to.

## I11. Year selection and the meaning of the annual `year` label

**Issue.**
- `between(year=...)` works only together with `season=`. For annual data we use date strings (`between("2015-01-01", "2021-12-31")`).
- It is not documented whether an annual row labelled 2021 is the calendar year or the agricultural year 2021-22 (July to June). O5's reasoning depends on this: wells failing early in 2022 belong to agricultural year 2021-22.

**Ask.**
- `between(years=(2015, 2021))` for annual data.
- A documented definition of the annual `year` label.

**We will change.** Use `years=`. Set O5's `YEAR` from the documented definition instead of the current assumption, which is marked "check it" in the code.

## I12. Irrigation-source shares

**Need.** SEFT's rules are gated by system archetypes: canal-irrigated, groundwater-irrigated, tree crops. These need the share of irrigated area by source. They are not columns in our column map.

**Now.** `kg.evaluate_rule` skips the system gate and prints a `[KG gap]` line.

**Ask.** If CoRE Stack has irrigation-source shares, expose them. If not, say so, and we will record the archetypes as a KG gap.

**We will change.** Apply the gates.

## I13. Drainage network (later)

**Need.** The static data has `n_upstream` and a connectivity field. Edges between micro-watersheds (an upstream area's recharge feeding a downstream area's storage) are not yet in the KG: every edge is `same_entity`. When they are added, testing them will need upstream and downstream neighbours.

**Ask.** `aoi.mws.upstream_of(id, hops=...)` and `downstream_of`, or an edge list.

**We will change.** `kg.neighbourhood` will gain a spatial step that can cross to neighbouring micro-watersheds.

## I14. The bbox index is read back as data

**Issue.** An `AoI(..., bbox=...)` builds a bbox index. `_bbox_sidecar_path` writes it inside the static directory when that directory is writable (`static.bbox_index.parquet`). Static scans then glob `**/*.parquet` and pick the index up as data, failing with `SchemaError: extra column in file outside of expected schema: minx`. Every later scan of that data root fails too, including scans by other scripts, until the file is deleted. Found when running the examples on real data (`realdata/run_outputs.py`).

**Now.** The runner makes the static directory read-only, which sends the index to `~/.cache/core_lens/`. `tests/run_all.sh` deletes the file before each script.

**Ask.** Always write the sidecar outside the dataset directory, for example in `~/.cache/core_lens/`, or exclude `*.bbox_index.parquet` from the scan glob.

**We will change.** Remove the workarounds.

