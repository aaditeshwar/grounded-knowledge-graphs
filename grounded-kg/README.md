# grounded-kg/: the grounded knowledge graph

Written by [`code/seft_to_grounded_kg/transform_seft.py`](../code/seft_to_grounded_kg/) from SEFT's causal graph. Do not edit by hand: change `mapping.json` and re-run.

| File | What it is |
| --- | --- |
| `concepts.json` | MWS concepts: variables (stock, flow, ratio, event, static context) and conditions, each with its kind, entity type and SEFT origin |
| `edges.json` | MWS edges: mechanism, accumulation, definitional, structural, and observation edges from concepts to indicators; each with sign, relation, `applies_in`, `context_effects`, spatial relation and evidence |
| `waterbody/concepts.json`, `waterbody/edges.json` | Waterbody and zone-of-influence concepts and edges, including cross-entity edges to the MWS |
| `indicators.json` | Indicator registry: SEFT's `variables.json` entries (MWS and waterbody), shared with SEFT |
| `links.json` | Links between MWS and waterbody concepts (aggregation over contained waterbodies, zone of influence) |
| `CHANGELOG.md` | Every split, re-sign, re-route, kind change and addition relative to SEFT, and the summary of the derived rules |

The graph holds types of relationships only. Data about named places and periods is in [`entity-data/`](../entity-data/); rules and signals built on the graph are in [`derived/`](../derived/).
