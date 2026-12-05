# examples/: CoRE Lens code that links back to the grounded KG

Nine worked examples for ten benchmark queries, chosen because the KG has to decide what the code computes: the query names an outcome or a mechanism ("water stress", "need recharge work", "why wells dried"), not a dataset. Queries that only need knowledge of CoRE Stack columns and CoRE Lens methods are left out.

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
- `kg_guided.py`: the **reference** code, CoRE Lens code in which every KG decision goes through `kglens.py`, which prints a `[KG]` citation line, and whose steps are marked `# [S1]`, `# [S2]`, ... to match the reasoning. Each script starts by calling `kg.suggest()` on the query, then writes the chosen KG ids out explicitly so the trace can be checked; it walks the graph with `kg.upstream()`, `kg.downstream()` or `kg.neighbourhood()`; and it runs the statistics with CoRE Lens's `stats` methods (anomaly, correlate, change, test, similarity) and `aggregate`;
How the reference code was written: [METHODOLOGY.md](METHODOLOGY.md). The reference is the upper reference point for the LLM loop below; it is not ground truth. Judging any of the scripts needs reference answers written by people who know these places (helper problem H5). Code written without the KG now comes from the LLM loop (`llm/`), not by hand.

How `kglens.py` works (entry-point search, graph traversal, indicators, contexts, rules, checks, the bridge to CoRE Lens, limits): [KGLENS.md](KGLENS.md). What we need from CoRE Lens and what we will change when it arrives: [CORE_LENS_ISSUES.md](CORE_LENS_ISSUES.md).

## KG-assisted code generation with an LLM

[llm/](llm/) runs the loop *question → LLM plans KGLens queries → KGLens answers → LLM writes CoRE Lens code without and with the answers*, with Ollama, an API or hand-supplied responses, and logs every prompt and response ([llm/METHODOLOGY.md](llm/METHODOLOGY.md)). The query interface it uses is `kgquery.py` ([KGLENS.md](KGLENS.md), section 4a). The demonstration run is in `llm/runs/demo/`, with the outputs of the reference and both LLM scripts on real CoRE Stack data (`realdata/`), and is shown in the browser's Code generation tab.

## Real data

`realdata/build_real_root.py` converts the CoRE Stack tehsil data cached in the SEFT repository (seven tehsils: three in Pune, Krishna basin; four in Godda, Ganga basin; 521 micro-watersheds, 2017–2024) into a CoRE Lens data root; the result is in `realdata/core-real/`. `realdata/run_outputs.py` runs the reference and the LLM scripts of a run on it and stores their outputs in the run's log. Questions about places outside these tehsils run on a stand-in (the same data relabelled), stated at the top of every output.

## Running

```sh
pip install "core-lens[core,spatial,stats]"
cd examples/o5_krishna_wells_2022
python kg_guided.py --data /path/to/core-lens/data      # or ../realdata/core-real
```

`kglens.py` computes each KG indicator from its expression in `grounded-kg/indicators.json`, evaluates the derived rules exactly as SEFT does, and resolves CoRE Stack fields to CoRE Lens column names through **`columns.json`, which is not yet confirmed against the CoRE Lens build**: put the right column name first for each field an example uses. Scope words (district, basin, state) map to CoRE Lens columns through the same file. `support/contexts.json` is SEFT's context registry, used to classify micro-watersheds by aquifer, canal, rainfall, terrain and cropping.

`tests/run_all.sh` runs every reference script on synthetic data (random values) to check that the code runs and every indicator compiles; it says nothing about results. `build_index.py` bundles the examples into `index.json` for the KG browser and checks that every KG id the examples name exists.

Nothing here writes to the KG or to `entity-data/`.
