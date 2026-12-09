# core-seft: changes that would make LLM code generation reliable

These requests come from the qwen2.5:14b runs (`runs/qwen25-14b`, `runs/qwen25-14b-ctx`, `runs/live`, 7 December 2026). Across the two batch runs, 25 of 36 generated scripts failed:

| Cause | Failures | What would have prevented it |
|---|---|---|
| Place arguments: `("Pune", "Pune")`, `("Andhra Pradesh", "Krishna")`, `("Bihar", "Godda")`, `("Rajasthan", "Barmer")` → `CacheMiss`; a tuple or string used as a table | 10 | One place-based entry point; cached places listed; errors that suggest (C1, C5) |
| Yearly names (`hydro.precipitation`, `year`) used on the snapshot table | 6 | One table call with an explicit time grain, or both grains in one frame (C1, C2) |
| Python and Polars mechanics: missing imports, `with_column`, `.dt.month()` on an integer year, using a column in the same `with_columns` that creates it | 8 | Checks on our side (static check and dry run), not core-seft |
| An invented column (`canal_present`, a class value used as a column name) | 1 | A machine-readable schema with categorical values (C3) |

Only one failure was an invented column name. Most came from the shape of the API around the data.

## C1. One public table function, keyed by place

Something like:

```python
Session.table(kind="mws", places=["Pune", ("Jharkhand", "Godda")], grain="entity" | "year" | "season") -> pl.DataFrame
```

- **Places.** Accept a district or tehsil name, or a `(state, district[, tehsil])` tuple. Resolve names against what is cached.
- **Grain.**
  - `entity`: today's snapshot, one row per micro-watershed.
  - `year`: one row per micro-watershed and agricultural year, the yearly series exploded.
  - `season`: one row per micro-watershed, year and season (kharif, rabi, zaid) from `hseas`.
- **Context and scope columns on every grain:** `state`, `district`, `tehsil`, `basin`, every `ctx_*`, and `share_*`. Yearly code then never needs a join back to the snapshot.
- **Duplicates.** A micro-watershed that crosses a tehsil boundary appears once, in a stated way.
- **Public only.** No private methods are needed. `coredata.py` now calls `_district_mws`, `_activate`, `_knowledge` and `_versions`.

## C2. Yearly data as real typed series

- `Session.data(..., detail=True)` should return yearly values as lists of numbers, not strings. `coredata.year_panel` currently parses strings with a regex.
- `year` should be an integer agricultural-year label. The metadata should say what label 2021 means (July 2021 to June 2022?).
- Seasonal values (`hseas.*`) should be available in long form with a `season` column, so seasonal questions need no month arithmetic.

## C3. A machine-readable schema

```python
Session.schema(kind="mws", grain="entity" | "year" | "season") -> list[dict]
# {name, dtype, unit, label, description, group, values (for categoricals), kg_indicator, expr}
```

- Build it from `variables.json`, `contexts.json` and the table itself, so it cannot drift from the data.
- `values` lists the categories actually present (`ctx_aquifer`: `hard_rock`, `alluvium`).
- `kg_indicator` gives the KG/SEFT indicator id the column carries. KGLens can then say "use column `dg_share`" instead of showing the SEFT expression over raw fields (`soge.class_name`, `canal.n`), which models copy into code.
- The code-generation prompt is generated from this. There is no hand-written column list.

## C4. Condition outcomes as columns

Expose the SEFT rule results for each entity, for example with `Session.table(..., conditions=True)`:

- `<rule>__holds`, `<rule>__intensity`;
- the signals that fired, with their grades.

Questions such as O2, O3, O4, P5 and E2 ask which places are stressed. Today the model has to reimplement SEFT's triggers and thresholds from a text description, and gets them wrong. With these columns it filters and ranks instead, and the KG clarification explains why each condition holds.

## C5. Places and errors that help

- `Session.places()` should list the cached states, districts and tehsils, with basin, as a table.
- `CacheMiss` should say what was asked for, what is cached and the closest matches. For example: "('Pune', 'Pune') is not a (state, district); did you mean ('Maharashtra', 'Pune')?"
- An unknown field or column should raise an error that suggests the nearest valid names by spelling and by label. The suggestions come from the schema, not from a list of past mistakes.

## C6. Speed

The first `mws_table()` call takes about 10 s ("computing mws for cached tehsils (not computed)"). A generate, check and repair loop runs scripts several times. Persist the computed tables per knowledge version so that later loads take well under a second.

*Done:* results and district tables are saved under `computed/` and reused while their stamps hold (core-seft 0.5.5); `python -m seft.cli update` (or `Session.update()`) brings every cached district up to date after a pack, code or cache change.

## Not for core-seft

These stay in the experiment code (`kg_assist.py`), not the library:

- the stand-in mapping (Krishna → Pune, Godavari → Godda, ...);
- the static check and dry-run checks on generated code;
- the retry loop.
