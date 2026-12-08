# CoRE Lens: bugs and requests from the grounded-KG experiments

This file is for the CoRE Lens team. It lists bugs we found and features we need, based on two rounds of work:

1. **The KG-guided examples written on CoRE Lens** (commit `4593e0b`, synthetic and then real data). These produced the first issue list (I1–I14).
2. **The LLM code-generation loop on core-seft's tables** (`examples/coredata.py`, core-seft 0.5.5, December 2026). We moved the examples from CoRE Lens to core-seft because the loop needed things core-seft could give quickly: a schema with units and labels, SEFT's derived variables, condition columns and place lookup. That experience shows what CoRE Lens would need for LLM-written analysis code to run against it directly.

**Checked against:** CoRE Lens `7901e22` (8 December 2026) and the documentation at <https://apoorvakashyap.github.io/core-lens/>. The six commits since `4593e0b` change only the documentation and dependencies. Every earlier issue is therefore still open. Each item says whether it was checked in the source, in the documentation, or both.

## Why the API shape matters more than the data

In the first LLM runs on core-seft (qwen2.5:14b, two batch runs, 36 scripts), 25 scripts failed. Only one failure came from an invented column name. The rest came from how the data was reached:

| Cause | Failures |
|---|---|
| Place arguments: a `(state, district)` tuple in the wrong order, a place that is not cached, a tuple used as a table | 10 |
| Yearly fields used on the snapshot table, or the reverse | 6 |
| Python and Polars mechanics | 8 |
| An invented column, or a category value used as a column name | 1 |

After core-seft added one table call per grain, a schema, place lookup and errors that suggest alternatives (`CORE_SEFT_REQUESTS.md`), 25 of 27 scripts ran in the next run. Most of the requests below ask CoRE Lens for the same properties.

## Summary

**Bugs** (wrong behaviour now)

| # | Bug | Severity | Checked in |
|---|---|---|---|
| B1 | The bbox index sidecar is written inside the static dataset and then read back as data | high: every later scan of that data root fails | source |
| B2 | `anomaly(mode="timeseries")` drops every micro-watershed on annual series with no warning (MAD, CUSUM) | high: empty result, silently | source |
| B3 | `aggregate(by=None)`: the docstring says "collapses all rows to one"; the code groups by entity | medium: wrong mental model | source |
| B4 | The documentation and the code disagree in several places | medium | docs and source |

**Requests for LLM-written code** (from the core-seft experience)

| # | Request | Priority |
|---|---|---|
| R1 | A machine-readable column catalogue: name, unit, label, definition, categories, resolution, years | highest |
| R2 | Errors that name the nearest valid columns and places | high |
| R3 | A list of the places a data root covers, with lenient place matching | high |
| R4 | Static columns on annual and sub-annual results | high |
| R5 | A documented annual `year` label, and `years=` for annual data | high (correctness) |
| R6 | Registered derived columns, so SEFT's indicators can live in CoRE Lens | medium |
| R7 | A short API card for code generators, and forgiving accessors | medium |
| R8 | Persistent caches across processes | medium |

**Requests for analysis** (from the examples; carried over from the first list)

| # | Request | Earlier id |
|---|---|---|
| A1 | A public `Result` from a DataFrame, plus `filter` and `join` on a `Result` | I1 |
| A2 | `change()` between multi-year periods, per entity | I5 |
| A3 | Partial correlation (`correlate(..., controls=[...])`) | I6 |
| A4 | `similarity` with several targets, exact-match keys and a candidate set | I7 |
| A5 | Polars expressions accepted wherever a stats method takes a column | I8 |
| A6 | Season windows in `Result.metadata`, and regional defaults | I10 |
| A7 | Irrigation-source shares as columns | I12 |
| A8 | Upstream and downstream micro-watersheds on the drainage network | I13 |

---

## Bugs

### B1. The bbox index sidecar is read back as data

**What happens.** `utils/spatial.py:_bbox_sidecar_path` writes `<static>.bbox_index.parquet` *inside* a partitioned static directory when the directory is writable. `utils/polars_utils.py:parquet_scan_path` turns a directory into `<dir>/**/*.parquet`, so the sidecar matches the glob. The next static scan reads it as a data partition and fails:

```
SchemaError: extra column in file outside of expected schema: minx
```

Every later scan of that data root fails too, including scans from other processes, until someone deletes the file.

**How to reproduce.** Build `AoI(data_root, bbox=(...))` on a writable local data root, then read `aoi.mws.static.df()` in a new process.

**Fix.** Always write the sidecar under `~/.cache/core_lens/` (the read-only fallback already does this), or exclude `*.bbox_index.parquet` in `parquet_scan_path`. The Caching Policy page should also say where on-disk sidecars go; it covers only in-memory caches now.

**Our workaround.** `tests/run_all.sh` deletes the file before each script, and the runner makes the static directory read-only.

### B2. Timeseries anomaly empties the result without a warning

**What happens.** `_MIN_OBS` sets 8 baseline observations for MAD, CUSUM and the cross-sectional methods, and 24 for STL. CoRE Stack's annual series are about 7–8 years long, so a 2015–20 baseline has 6.
- In timeseries mode with MAD or CUSUM, each short entity is skipped (`n_dropped += 1`, around `stats.py:1007`) with **no warning**. The result can be empty, and the only trace is `metadata["n_entities_dropped"]`.
- STL warns per entity.
- Cross-sectional mode raises `ValueError`.

So the same shortage gives three different behaviours.

**Fix.**
- A `min_obs=` argument, as `correlate` already has.
- One warning that gives the count when entities are dropped, and an error when all of them are.
- A documented minimum for annual data.

**Our workaround.** O5 falls back to its own MAD score in Polars when the result is empty.

### B3. `aggregate(by=None)`

The docstring and the Example Queries page say `None` "collapses all rows to one". The code uses `group_cols = self.key_cols`, which gives one row per entity over all years. We rely on the code's behaviour, so please fix the docstring. If one row for the whole AoI is also wanted, add `by="all"`.

### B4. Places where the documentation and the code disagree

| Topic | Documentation | Code |
|---|---|---|
| `change()` | "Change between two time periods"; the Statistical Analysis page does not name the absolute method | `from_period: int, to_period: int` (single years); `ChangeMethod.ABSOLUTE` is the default |
| Season defaults | Example Queries: "defaults to Kharif, Rabi, and Zaid", without saying when the default applies | `SeasonConfig` defaults: kharif 07-01–10-31, rabi 11-01–03-31, zaid 04-01–06-30, described as Indo-Gangetic values. The class docstring shows a different example (zaid 03-01–05-31). |
| `correlate(min_obs=)` | Used in an example, not defined | A per-group minimum, default 3 |
| `test(periods=)` | "requires an annual/year column" | Undocumented what happens on sub-annual data |

A reader cannot tell which of these is intended. Code generators copy the documentation, so a wrong page means wrong code.

---

## Requests for LLM-written code

These come from the core-seft experience. In each case core-seft already provides something, and the generated code became reliable once it did.

### R1. A machine-readable column catalogue (highest priority)

**Need.** A model writing code needs, for every column it can use:
- name;
- dtype;
- unit;
- a human label;
- a definition (an expression over source fields, or "source field");
- for categorical columns, the categories actually present;
- the resolution (static, annual or sub-annual);
- the years covered.

core-seft's `Session.schema(grain=...)` provides this. We generate the code-writing prompt from it, check every name in a script against it before running, and tie it to the KG: each KG indicator's note says which column carries it.

**Now in CoRE Lens.** `SchemaProfile` describes only key, geometry and time columns. Other columns are "ignored rather than rejected". Column names drop the CoRE Stack dataset prefix (`hydro.delta_g` becomes `delta_g`), which risks collisions; for example, a canal count and a works count could both be `n`.

**Ask.** `aoi.mws.schema(resolution=...)`, or a catalogue file CoRE Lens loads, returning the fields above plus the CoRE Stack layer and field each column comes from. Ideally also a free `tags` field, so the KG can record `kg_indicator` there.

### R2. Errors that suggest

**Need.** A repair loop is only as good as the error it reads. With core-seft:
- an unknown column raises `UnknownColumn` with the nearest names by spelling and by label;
- an unknown place raises an error with the closest cached places.

A small model fixes the script in one round when the error names the alternatives. It often fails when the error is a raw Polars `ColumnNotFoundError`.

**Ask.**
- A CoRE Lens error for a missing column, raised from `derive`, `aggregate`, the stats methods and `where`, listing close matches from the catalogue (R1).
- The same for `where(state=..., ba_name=...)` values that match nothing. Today an empty View is silent.

### R3. Places: what is covered, and lenient matching

**Need.** Place arguments were the largest cause of failure (10 of 25). Questions name places as people say them ("Nashik", "the Krishna basin", "Pune district").

**Now.** `AoI(tehsil=..., district=..., state=...)`, `village=` and `mws_id=` exist. Nothing says which places a data root covers, and basins are reached only through `where(ba_name=...)`.

**Ask.**
- `AoI.places(data_root)`: a table of the states, districts, tehsils and basins present.
- Case- and spelling-tolerant matching that reports what a name was read as.
- `basin=` as a boundary option, or a documented guarantee that `ba_name` is a static column everywhere. core-seft has no basin column, and we keep a hand-written district-to-basin table.

### R4. Static columns on annual and sub-annual results

Carried over from I2; checked in the source, still missing. Most KG indicators mix annual fields with static ones (for example forest share = forest area / MWS area), and context classes (aquifer, canal, terrain) are static but needed on every time series. core-seft puts context and scope columns on every grain, and generated code then never needs a join.

**Ask.** `aoi.mws.between(...).annual.with_static(["aquifer_class", "area_ha"])`, or `include_static=` on the View.

### R5. What the annual `year` label means, and `years=` for annual data

Carried over from I11; checked in the source, still undocumented.
- `between(year=...)` works only together with `season=`. Annual data needs date strings.
- Whether annual 2021 is the calendar year or the agricultural year 2021–22 (July to June) is not documented. A question about "wells failing in early 2022" depends on it.

core-seft documents its year as an agricultural-year label.

**Ask.** `between(years=(2015, 2021))` for annual data, and a documented definition of the label in the schema (R1).

### R6. Registered derived columns

**Need.** SEFT defines 171 indicators as expressions over CoRE Stack fields: shares, slopes, coefficients of variation, worst-to-best ratios. core-seft computes them and exposes them as columns, which is why generated code can say `dg_share` instead of re-deriving it (and getting the formula wrong).

**Ask.** A way to register named derived columns on an entity: an expression in Polars or a small expression language, with unit and label. They should appear in the catalogue (R1) and be computed lazily on request. The plugin system is the natural place. The KG's indicator registry could then be loaded as a plugin.

Diagnostic conditions (SEFT's rules) should stay in core-seft. CoRE Lens should be able to read core-seft's condition outputs as an entity or a joined table.

### R7. An API card for code generators, and forgiving accessors

**Need.** Our static checker auto-fixes recurring model mistakes, and several would also hit CoRE Lens:
- `.collect()` called on an eager frame;
- `.schema()` called as a method;
- `pl.count()`;
- using a `Result` where a DataFrame is needed, or the reverse.

**Ask.**
- A one-page "API card" in the documentation: the ten calls generated code should use, what each returns (View, Result or DataFrame), and the five common mistakes.
- `Result.collect()` as an alias for `df()`.
- `Result.schema` as a property.
- A clearer error when a stats method is called on a View.

### R8. Persistent caches

**Need.** A generate, check, repair and run loop runs the same script several times in new processes. CoRE Lens caches are in-process only ("unbounded, no TTL", per the Caching Policy page), so every run pays for boundary resolution and index building again. core-seft persists computed tables per knowledge version.

**Ask.** An optional on-disk cache for the boundary resolution and the schema and bbox index, keyed by data version.

---

## Requests for analysis (carried over)

These are unchanged since the first list. Each was re-checked in the `7901e22` source.

### A1. A public `Result` from a DataFrame, and `filter` and `join` on a `Result` (I1)

The `Result(...)` constructor is documented, but it takes internal arguments (`resolution`, `entity`, `key_cols`). The KG decides which indicators to compute; the stats then run on subsets.

**Ask.** `Result.from_frame(df, like=result)`, `result.filter(expr)` and `result.join(other, on=key)`.

### A2. `change()` between periods (I5)

`change(column, from_period: int, to_period: int)` compares single years. "This year against its 2015–20 baseline" needs the means of two periods per entity.

**Ask.** Accept `(start, end)` tuples, giving one row per entity.

### A3. Partial correlation (I6)

The KG gives each edge's confounders: other causes of the same target. Testing an edge should control for them.

**Ask.** `correlate(columns, controls=[...], group_by=...)`, as a partial Pearson or Spearman correlation.

### A4. Similarity with several targets (I7)

"Find recovered micro-watersheds like these 60" needs:
- exact matching on the contexts that switch mechanisms on or off (aquifer, canal);
- distance on the continuous drivers;
- a candidate filter;
- standardisation.

**Ask.** `similarity(targets=[...], columns=..., match_on=[...], candidates=expr, standardise=True, top_n=3)`, returning `target | match | score | rank`.

### A5. Expressions in stats methods (I8)

**Ask.** Let `columns` take `pl.Expr` with an alias, for example storage change per unit of rainfall.

### A6. Season windows (I10)

Seasons are now configurable (`SeasonConfig`). The windows used are still not visible in a result, and the default is labelled Indo-Gangetic while much of the data is peninsular.

**Ask.**
- `Result.metadata["season_windows"]`.
- Regional default configurations, or a pointer to where the data's own season definition comes from.

### A7. Irrigation-source shares (I12)

SEFT's rules are gated by system archetypes (canal-irrigated, groundwater-irrigated). These need the irrigated area by source.

**Ask.** Expose the shares if CoRE Stack has them. If not, say so, and we will record the archetypes as a KG gap.

### A8. The drainage network (I13)

The KG will gain edges between micro-watersheds, such as upstream irrigation affecting downstream storage. The static data has `n_upstream` and a connectivity field.

**Ask.** `aoi.mws.upstream_of(id, hops=...)` and `downstream_of`, or an edge list.

---

## What we will change when these land

- **R1, R2, R3, R4, R5:** generated code can target CoRE Lens directly. `coredata.py` would become a thin layer, or be dropped.
- **R6:** the KG's indicator registry loads as a CoRE Lens plugin. Indicators are defined once, not in SEFT, core-seft and the KG separately.
- **B1, B2, A1–A5:** the workarounds in the reference examples are removed (`as_result`, O5's fallback, `residual_ranks`, E5's per-target loop, the sidecar deletion).

## Earlier ids

Other files (`KGLENS.md`, `METHODOLOGY.md` and the example notes) still cite the first list's ids. They map to this list as follows.

| Earlier | Now | | Earlier | Now |
|---|---|---|---|---|
| I1 | A1 | | I8 | A5 |
| I2 | R4 | | I9 | R1 |
| I3 | B3 | | I10 | A6 |
| I4 | B2 | | I11 | R5 |
| I5 | A2 | | I12 | A7 |
| I6 | A3 | | I13 | A8 |
| I7 | A4 | | I14 | B1 |
