# examples/: CoRE Lens code that links back to the grounded KG

Nine worked examples for ten benchmark queries, chosen because the KG has to decide what the code computes: the query names an outcome or a mechanism ("water stress", "need recharge work", "why wells dried"), not a dataset. Scripts read core-seft tables through `coredata.py` (`cd.table(place, grain=...)`).

| Folder | Query | What the KG decides |
|---|---|---|
| `o5_krishna_wells_2022` | O5 | The candidate causes of well failure, which a normal rainfall total does and does not rule out, and where each applies |
| `e3_godavari_forest_recharge` | E3 | That the question is edge e027 with unclear sign; what to control and stratify on; the result as evidence per context |
| `o4_nashik_recharge_priority` | O4, E4 | Selection criteria as derived rules, weighted by grounding; a justification generated from derivations |
| `o1_landuse_water` | O1 | Every land-use to water path, each edge tested in its context; untestable paths named |
| `p5_godavari_water_stress` | P5 | "Water stress" as seasonal conditions, each with its rule |
| `e2_drought_prone_water_balance` | E2 | "Drought-prone" as a condition; "water balance" as the stock-and-flow structure |
| `e5_luni_similar_recovery` | E5 | Which contexts must match exactly and which drivers set the distance; what "recovery" means |
| `o2_barmer_briefing` | O2 | Briefing sections as conditions, each claim with grounding and explanation |
| `o3_krishna_godavari_health` | O3 | "Health" as conditions; "why" through signals, mechanisms and contexts |

Each folder has:

- `example.json`: the query, the reasoning steps (each citing the KG elements it uses), the pitfalls a script without the KG tends to fall into (a checklist for judging LLM-written code), the KG gaps the example exposes, and how to read the output;
- `kg_guided.py`: the **reference** code. Every KG decision goes through `kglens.py`. Data comes from `coredata.table()`; a missing column stops the script with valid alternatives (`cd.need`) instead of being skipped. Comparisons use Polars correlations (`cd.corr`).
How the reference code was written: [METHODOLOGY.md](METHODOLOGY.md). The reference is the upper reference point for the LLM loop below; it is not ground truth. Judging any of the scripts needs reference answers written by people who know these places (helper problem H5). Code written without the KG now comes from the LLM loop (`llm/`), not by hand.

How `kglens.py` works: [KGLENS.md](KGLENS.md). Column names: `coredata.schema(grain)` (generated into the prompts by [llm/datadoc.py](llm/datadoc.py)).

## KG-assisted code generation with an LLM

[llm/](llm/) runs *question → LLM plans KGLens queries → KGLens answers → LLM writes core-seft code without and with the answers*. Logs: [llm/METHODOLOGY.md](llm/METHODOLOGY.md). Demo run: `llm/runs/demo/`. Set `CORE_SEFT_DATA` / `OLLAMA_*` in the repository `.env`.

## Running

```sh
cd examples/o5_krishna_wells_2022
python kg_guided.py
```

`kglens.py` compiles indicators from `grounded-kg/indicators.json` and derived rules as SEFT does. `support/contexts.json` is SEFT's context registry. Rows come from `coredata.table()` at the entity, year or season grain.

`tests/run_all.sh` runs every reference script on synthetic data (random values) to check that the code runs and every indicator compiles; it says nothing about results. `build_index.py` bundles the examples into `index.json` for the KG browser and checks that every KG id the examples name exists.

Nothing here writes to the KG or to `entity-data/`.
