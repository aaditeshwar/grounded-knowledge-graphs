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
| [`examples/`](examples/) | **CoRE Lens code generation guided by the KG.** Nine queries from the CoRE query list that need the KG, each with KG-guided code, a no-KG baseline, and the step-by-step reasoning with every KG element it cites. `kglens.py` reads the KG: entry-point search over concept aliases, graph traversal, SEFT's rules compiled to Polars, and a bridge to CoRE Lens's stats ([KGLENS.md](examples/KGLENS.md)). `kgquery.py` is a query interface for LLMs, and [`examples/llm/`](examples/llm/) runs and logs the loop in which an LLM plans KGLens queries and writes code without and with the answers. Column names in `columns.json` are not yet confirmed against CoRE Lens; needs are listed in [CORE_LENS_ISSUES.md](examples/CORE_LENS_ISSUES.md). |
| [`browser/`](browser/) | The KG browser: graph views, rules and signals traced into the KG, code generation examples, the LLM loop log, indicators, instance records, JSON files, changelog. |
| [`docs/`](docs/) | The research-area document (v1.1) and the schema (v0.1), as PDF and Markdown. The diagrams are in the PDFs. |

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

## Browse

```sh
python -m http.server 8000      # from the repository root
# open http://localhost:8000/browser/
```

The browser reads the folders above directly. A published copy is at <https://claude.ai/artifact/XpduBJ1sAMAmeUw5QuGZG7>.

## Status

Schema v0.1, first transformation. SEFT stays the source of the rules; whether to upgrade SEFT to the schema or keep this transformation layer is still open. Instance records marked *illustrative* are format examples, not real data.
