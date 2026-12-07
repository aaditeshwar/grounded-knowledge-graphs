# examples/: reference code on core-seft tables, with and without the grounded KG

Nine worked examples. Five need the KG to decide what the code computes: the query names an outcome or a mechanism ("water stress", "why wells dried"), not a dataset. Four are data-only controls from the same benchmark list: the question names the quantities and the place, and the work is operations on the data. Scripts read core-seft tables through `coredata.py` (`cd.table(place, grain=...)`). Each example stresses the system in a different way, so repeat runs stay short.

| Folder | Query | Route | What it stresses |
|---|---|---|---|
| `o5_krishna_wells_2022` | O5 | KG + data | Candidate causes of well failure from the KG; one year against each micro-watershed's other years (year grain with per-watershed summaries) |
| `p5_godavari_water_stress` | P5 | KG + data | "Water stress" as seasonal conditions; the season grain |
| `o3_krishna_godavari_health` | O3 | KG + data | "Health" as conditions; two places in one table, condition columns |
| `e5_luni_similar_recovery` | E5 | KG + data | Which contexts must match and which drivers set the distance; a search across all cached places |
| `o2_barmer_briefing` | O2 | KG + data | A long briefing; a stand-in that matches the place's contexts poorly |
| `p2_nashik_groundwater_change` | P2 | data only | Change between two years from yearly changes; missing values; a biased series read as a ranking |
| `p3_nashik_slope_cropping` | P3 | data only | Building groups and a significance test with no statistics library |
| `p7_barmer_seasonal_water` | P7 | data only | Seasonal areas by year and the trend of their gap |
| `d1_pune_social_profile` | — | data only | Census columns apportioned to micro-watersheds; population weighting; coverage |

`test_questions.json` adds five short questions with no reference script, to test routing: two KG-only questions (one naming a place only as an example), one that needs data but names no place, one out of scope, and one partly in scope.

Each folder has:

- `example.json`: the query, the reasoning steps (each citing the KG elements it uses), the pitfalls a script without the KG tends to fall into (a checklist for judging LLM-written code), the KG gaps the example exposes, and how to read the output;
- `kg_guided.py` (KG + data) or `reference.py` (data only): the **reference** code. In `kg_guided.py` every KG decision goes through `kglens.py`. Data comes from `coredata.table()`; a missing column stops the script with valid alternatives (`cd.need`) instead of being skipped. Comparisons use Polars correlations (`cd.corr`).
How the reference code was written: [METHODOLOGY.md](METHODOLOGY.md). The reference is the upper reference point for the LLM loop below; it is not ground truth. Judging any of the scripts needs reference answers written by people who know these places (helper problem H5). Code written without the KG now comes from the LLM loop (`llm/`), not by hand.

How `kglens.py` works: [KGLENS.md](KGLENS.md). Column names: `coredata.schema(grain)` (generated into the prompts by [llm/datadoc.py](llm/datadoc.py)).

## KG-assisted code generation with an LLM

[llm/](llm/) runs *question → LLM plans KGLens queries → KGLens answers → LLM writes core-seft code without and with the answers*. Logs: [llm/METHODOLOGY.md](llm/METHODOLOGY.md). Demo run: `llm/runs/demo/`. Set `CORE_SEFT_DATA` / `OLLAMA_*` in the repository `.env`.

## Running

```sh
cd examples/o5_krishna_wells_2022
python kg_guided.py
```

`kglens.py` compiles indicators from `grounded-kg/indicators.json` and derived rules as SEFT does. `support/contexts.json` is SEFT's context registry. `support/places.json` holds the main basin of each SEFT district and the contexts of places the examples name that are not cached; a place outside the cache uses the cached district whose micro-watersheds match its contexts best (`coredata.resolve_place`). Rows come from `coredata.table()` at the entity, year or season grain.

`tests/run_all.sh` runs the tests and every reference script on the core-seft cache to check that the code runs; it says nothing about whether results are right. `build_index.py` bundles the examples into `index.json` for the KG browser and checks that every KG id the examples name exists.

Nothing here writes to the KG or to `entity-data/`.
