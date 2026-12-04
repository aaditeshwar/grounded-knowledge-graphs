# derived/: rules and signals derived from the grounded KG

Written by [`code/seft_rules_to_derived/derive_rules.py`](../code/seft_rules_to_derived/). SEFT's thresholds, triggers and intensities are kept unchanged, so each derived rule asserts exactly what SEFT's rule asserts. What is added is the link back to the graph.

| File | What it is |
| --- | --- |
| `signals.json`, `waterbody/signals.json` | Each signal with a `derivation` (indicators, the concepts that observe them and what "on" means for each, contexts, archetypes, anything not in the registry), a `link_status` and the rules that use it (`used_by`) |
| `rules.json`, `waterbody/rules.json` | Each rule with `asserts` (the condition concept), `signals` by role, SEFT's trigger and intensity, a `derivation` (concepts, edges, observation edges, indicators, contexts, archetypes, and one `link` per signal), `gaps` and a `grounding` status |
| `REPORT.md` | Grounding table for every rule and the list of gaps: a starting point for the knowledge-gap register |

## How a rule links back to the KG

Each rule asserts one condition concept. Each evidence signal is traced from its indicator, through an observation edge, to the concept it observes, and from there to the condition along the shortest causal path (an observed *cause*), from the condition to it (an observed *effect*), or through a nearby common driver (*shared cause*, at most three edges in all). The product of edge signs along the path is compared with the signal's direction: a signal that fires when its concept is high must push the condition towards holding. Context signals are matched to `applies_in` and `context_effects` on the edges; system signals to archetypes.

*Grounded*: every evidence signal reaches the condition with agreeing sign and every context is in the KG. *Partly grounded*: at least one agreeing link. *Ungrounded*: none. *No condition in KG*: the rule's condition is not yet a concept (all waterbody rules for now).

Where a gap is real, the fix may belong in the KG (a missing edge, context or observation) or in the rule (a signal used against the KG's sign); the report does not decide which.
