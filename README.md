# Grounded knowledge graphs for landscape diagnosis

A knowledge graph of how landscapes work (hydrology, climate, ecology and the social processes around them), grounded in CoRE Stack data, and the diagnosis rules derived from it. The first version is built from [SEFT](https://act4d.iitd.ac.in/seft/web/index.html)'s causal graph, rules and signals (waterbody-atlas branch, commit `a77407d`), rewritten into the canonical schema v0.1.

The research area this belongs to, and the schema, are described in [`docs/`](docs/).

## Layout

The repository keeps data apart from code, and the graph apart from what is derived from it and from data about named places.

| Folder | What it holds |
| --- | --- |
| [`grounded-kg/`](grounded-kg/) | **The grounded KG.** Concepts, edges (mechanism, accumulation, definitional, structural, observation), the indicator registry, MWS–waterbody links, and the changelog against SEFT. Types of relationships only. |
| [`derived/`](derived/) | **Derived artefacts.** SEFT's signals and stress/opportunity rules (MWS and waterbody), each with a derivation that links it back to the grounded KG, a sign check and a list of gaps; `REPORT.md` summarises the grounding. |
| [`entity-data/`](entity-data/) | **Instance records** about named CoRE Stack entities and time periods: SEFT's ground-truth labels, and format examples for community answers and statements. Linked to the graph by id. |
| [`code/seft_to_grounded_kg/`](code/seft_to_grounded_kg/) | SEFT causal graph → grounded KG: `transform_seft.py` and its hand-authored spec `mapping.json`. |
| [`code/seft_rules_to_derived/`](code/seft_rules_to_derived/) | SEFT signals and rules → derived artefacts linked to the grounded KG: `derive_rules.py`. |
| [`examples/`](examples/) | **Code generation guided by the KG.** Nine queries that need the KG, each with KG-guided Polars code on core-seft tables (`examples/coredata.py`). `kglens.py` and `kgquery.py` query the KG; [`examples/llm/`](examples/llm/) runs the LLM loop. Column names come from core-seft's schema (`coredata.schema()`). |
| [`browser/`](browser/) | The KG browser: graph views, rules and signals traced into the KG, code generation examples, live chat, data (indicators, instance records, JSON files), methodology (with the changelog). |
| [`docs/`](docs/) | The research-area document (v1.1) and the schema (v0.1), as PDF and Markdown (the diagrams are in the PDFs); `methodology.md`, the browser's Methodology tab. |

## Rebuild

Both scripts read a SEFT checkout and never change it.

```sh
git clone -b waterbody-atlas https://github.com/aaditeshwar/social-ecological-functional-types ../seft
git -C ../seft checkout a77407d
make SEFT=../seft            # runs both steps
```

or step by step:

```sh
python code/seft_to_grounded_kg/transform_seft.py --seft ../seft     # writes grounded-kg/ and entity-data/labels_seft_groundtruth.json
python code/seft_rules_to_derived/derive_rules.py --seft ../seft     # writes derived/ and appends to grounded-kg/CHANGELOG.md
```

`transform_seft.py` stops with a list of errors if a SEFT node or edge has no mapping, an override matches nothing, or an accumulation edge does not run from a flow to a stock. When SEFT changes, extend `mapping.json` and re-run.

## Install

```powershell
python -m pip install -r requirements.txt
copy .env.example .env   # then edit paths
```

Environment (`.env` at the repository root; `python-dotenv` loads it):

| Variable | Role |
| --- | --- |
| `CORE_SEFT_DATA` | core-seft cache (`store/`, `computed/`, `registries/`). Default: sibling `social-ecological-functional-types/v2-reconciled/data`. |
| `CORE_SEFT_SRC` | Directory that contains the `core_seft` package if it is newer than the pip wheel (core-seft 0.5.5 or later: `Session.table`, `Session.schema`). |
| `OLLAMA_URL` | Ollama chat endpoint for live chat / `kg_assist.py`. |
| `OLLAMA_MODEL` | Model name (e.g. `qwen2.5:14b`). |
| `OLLAMA_NUM_CTX` | Context window requested from Ollama (default 16384). |
| `PLAN_MODE` | KGLens planner: `auto`, `full`, `types`, or `match`. |
| `RUN_TIMEOUT` | Seconds allowed for each generated analysis script. |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | Optional if `--backend` is not Ollama. |

`coredata.table(place, grain=...)` returns one Polars table: `grain='entity'` (one row per micro-watershed, SEFT indicator ids as columns), `'year'` (yearly series such as `hydro.precipitation`, `crop_ts`) or `'season'`. `coredata.schema(grain)` lists every column.

## Browse

Graph tabs only:

```sh
python -m http.server 8000      # from the repository root
# open http://localhost:8000/browser/
```

Live chat (and the same browser) via FastAPI:

```powershell
python examples/llm/serve.py
# open http://127.0.0.1:8080/browser/#live
```

**Keep the core-seft results up to date.** `coredata` reads SEFT's saved results (`CORE_SEFT_DATA/computed/`). When they are stale (a new knowledge pack or SEFT code, newly fetched tehsils), the first question recomputes every cached district before it can be routed, which can take minutes. After any such change, run this in the SEFT checkout before (re)starting `serve.py`:

```sh
python -m seft.cli update --check    # what is stale and why
python -m seft.cli update            # bring every cached district up to date (only stale parts are computed)
```

It uses `CORE_SEFT_DATA` (else SEFT's `data/`), so it updates the cache this repository reads.

The browser reads the folders above directly. A published copy is at <https://claude.ai/artifact/XpduBJ1sAMAmeUw5QuGZG7>.

## Status

Schema v0.1, first transformation. SEFT stays the source of the rules; whether to upgrade SEFT to the schema or keep this transformation layer is still open. Instance records marked *illustrative* are format examples, not real data.
