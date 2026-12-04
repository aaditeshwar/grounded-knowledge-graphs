# code/

| Folder | From | To |
| --- | --- | --- |
| [`seft_to_grounded_kg/`](seft_to_grounded_kg/) | SEFT `knowledge/causal_graph.json`, `variables.json`, `waterbody/variables.json`, `config/groundtruth/` | `grounded-kg/`, `entity-data/labels_seft_groundtruth.json` |
| [`seft_rules_to_derived/`](seft_rules_to_derived/) | SEFT `knowledge/signals.json`, `causal_graph.json` (`stresses`), `waterbody/signals.json`, `waterbody/rules.json`, `contexts.json`, `archetypes.json`, and `grounded-kg/` | `derived/` |

Run the first before the second. Both take `--seft <path to a SEFT checkout>`; other paths default to this repository's folders (see `--help`). Python 3.9+, standard library only.

`seft_to_grounded_kg/mapping.json` is the hand-authored part of the transformation: new concepts with their kinds and orientation, each SEFT node's default target, per-edge overrides (re-routing, re-signing, kind), added edges, SEFT edges turned into context effects, waterbody concepts and links, and the update log that heads the changelog.
