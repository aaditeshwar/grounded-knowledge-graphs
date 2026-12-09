# Grounded knowledge graphs for landscape diagnosis: technical report

Dec 9, 2026

## Summary

A grounded knowledge graph (KG) of landscape processes makes small local language models answer CoRE Stack questions better: in a 27-question run, a judge preferred the answer written with the graph on 18 of 19 questions it scored, with one tie.

The graph records how stocks, flows, land use and livelihoods in Indian micro-watersheds drive one another, and in which contexts. Every concept is bound to a CoRE Stack entity type and every measurable concept to the indicators that observe it. It holds types of relationships only; facts about named places live in instance records that point into it.

The first version was derived from the causal graph of SEFT, the social-ecological functional types framework behind the CoRE Stack's diagnosis atlas. It has 75 micro-watershed concepts, 3 waterbody concepts, 157 edges and 171 indicators. SEFT's 28 micro-watershed rules were traced back into it: 5 are fully grounded, 15 partly and 8 not at all.

Two tools use the graph. KGLens answers questions about it: causes, outcomes, paths, confounders, measurement, conditions and contexts. An LLM loop routes each question, writes analysis code with and without KGLens guidance, checks and repairs the code, runs it on real data, and compares the two answers.

With qwen2.5:14b on 27 questions, 25 of 27 scripts ran on real data, and both failures are now fixed automatically. The without-KG scripts needed 28 repair rounds in all, against 18 for the with-KG scripts. Judge scores out of 5 rose from 3.2 to 4.2 for logic and from 3.8 to 4.2 for grounding on the 10 questions that needed both the graph and data.

The main limits are a single source, coarse magnitudes, and a judge from the same model family as the writer. Section 10 and Appendix A set out the next steps: a domain review of both graphs, SEFT taking its causal graph from the KG, steward observations as inputs, and what-if, hidden-concept and simulation capabilities.

## 1 Motivation

Communities and stewards using the CoRE Stack ask questions that need mechanisms, not just indicator values. Three kinds recur:

- **Diagnosis:** "Why are wells failing here?" runs backwards from a symptom to its causes.
- **What-if:** "Will new farm ponds help?" runs forwards from an intervention to its effects.
- **Social:** "Who benefits if they do?" asks about distribution, which no hydrological model represents.

The CoRE Stack already describes about 250,000 micro-watersheds with yearly and seasonal indicators of rainfall, water balance, cropping, land use, terrain and social profile. Indicators describe a place. An answer needs to know how the quantities behind them drive one another, and where each link holds.

### 1.1 Why simulators alone fall short

Process models such as SWAT (Arnold et al., 1998) and LISFLOOD (Van Der Knijff et al., 2010) give forward magnitudes and respect conservation laws. Three things limit them for this use:

- **Inputs.** They need complete gridded inputs. A steward knows the uplands grow cotton; a simulator needs a crop map per pixel, and without one it runs ensembles with bounds too wide to act on.
- **Processes.** They model biophysics. Deeper borewells capturing recharge first, or a tank committee captured by a few households, are outside them.
- **Questions.** Diagnosis is an inverse problem, expensive and ill-posed for a forward model.

### 1.2 Why language models alone fall short

A language model asked directly answers fluently from its general knowledge. On CoRE Stack questions it invents variables, ignores the contexts in which a mechanism holds, and cannot say which column measures which process. Small local models, which projects like this one can afford to run, also write analysis code that often fails. Combining language models with knowledge graphs addresses the first problem (Hogan et al., 2021; Pan et al., 2024); this work also addresses the second.

### 1.3 A graph as a quantization of process knowledge

An edge in the graph is a coarse summary of a process: the sign of a sensitivity, over a region of context, sometimes with a lag or a threshold. For example, cropping intensity raises groundwater extraction where there is no canal. The graph is thus a piecewise-qualitative summary of what process models and empirical studies know, in the tradition of qualitative reasoning (Forbus, 1984; Kuipers, 1986).

The same idea runs through environmental modelling. Land-surface models collapse species into plant functional types (Bonan et al., 2002); hydrology classifies catchments by functional similarity (Wagener et al., 2007); SEFT's functional types follow the same logic. What is new here is doing it at national scale, bound to CoRE Stack data, with provenance for every edge, and revised from ground truth.

| Approach | Strength | Weak here because |
| --- | --- | --- |
| Process models | Forward magnitudes, conservation laws | Per-site calibration; forward only |
| Learned emulators | Scale | Extrapolate poorly; opaque |
| Panel causal inference | Finds real effects | Needs treated and comparable units |
| Participatory models | Co-constructed, contestable | Hand-built per site |
| Direct LLM answers | Broad, fluent | Invented variables; no contexts |
| Grounded KG | Cheap diagnosis at scale; sign-level what-if; traceable | Coarse magnitudes; must be tested on data |

The grounded KG should orchestrate simulators rather than compete with them: propagate where the answer is determinate, and say where a simulation is needed.

## 2 Use cases

One base graph serves six uses. Two are built today (diagnosis rules and code generation), two are partly built (what-if answers and explanations), and two are research (hidden concepts and simulation specifications).

| Use | What the graph does | Example | Status |
| --- | --- | --- | --- |
| 1 Diagnosis rules | A stress rule is a compiled graph path plus thresholds on indicators; each rule keeps its derivation | Groundwater over-extraction holds when the block stage of extraction is high and the MWS is hard rock, headwater or highly cropped | Built: SEFT's 28 MWS rules traced into the graph |
| 2 What-if answers | Propagate a change along signed edges, within the contexts where each holds; report where paths disagree | "If cropping intensity rises in a hard-rock MWS with no canal, what happens to wells?" Three paths, all +: more well failure | Partly: signs and contexts today; no magnitudes or lags |
| 3 Code generation | The subgraph names concepts, indicators, contexts, confounders and expected signs; code is written and checked against it | "Is cropping driving groundwater decline in Nashik?" Test where there is no canal; control for rainfall | Built: the LLM loop (sections 7–9) |
| 4 Hidden concepts | Infer what no dataset observes from what is observed | Wells failing: storage falling, in hard rock, with over-extraction holding; a community answer about well depth confirms it | Research: the graph lists the evidence, not yet a probability |
| 5 Explanations | Every answer is built from cited edges and rules, so it can be explained and challenged step by step | "Wells here fail because extraction for the rabi crop exceeds recharge (e006, e007), and hard rock stores little (e010)" | Partly: analyst-facing, in English |
| 6 Simulation specifications | Where the graph is ambiguous, say which simulator to run, where and under which scenario | "Will more tree cover raise groundwater?" The edge's sign is unclear (e027): run SWAT in hard-rock headwaters, forest against plantation | Research |

Two loops correct the graph. Ground-truth labels compared with rule assertions revise either a rule or an edge. Simulation results return as evidence about an edge, tagged with the simulator's model family.

### 2.1 What works today, and what needs more

The framework answers questions about signs and structure today. The table shows real KGLens results for five questions.

| Question | Today | Needs |
| --- | --- | --- |
| More cropping, no canal, hard rock: wells? | Determinate: + (three paths agree) | Magnitude and lag |
| Does tree cover raise groundwater? | Flags the edge as unclear | A context (soil, plantation type) or a simulation |
| Does canal irrigation raise groundwater? | No path | A missing edge: nothing feeds canal seepage |
| Are wells failing here? | Lists measurable causes and the over-extraction rule | A probability; a community observation |
| A check dam upstream: effect downstream? | No path | Edges between micro-watersheds; interventions as concepts |

### 2.2 Research areas around the graph

Four research areas and nine helper problems surround the graph (research-area document v1.1):

- **A. One graph from many sources.** Papers, SEFT, case studies, trait databases and community statements disagree; many disagreements are contexts, not errors.
- **B. Rules and ground truth.** When labels disagree with a rule, find the smallest revision that explains them, and decide whether it belongs in the rule or the graph.
- **C. What-if and simulation.** Propagate where the answer is determinate; simulate only where it is not, and bring the result back as evidence.
- **D. Partial observation.** Infer root-zone soil moisture, livelihoods and habitat quality abductively, with calibrated confidence.

Helper problem H1, KG-guided code generation, is the one built in this work. The others are ground-truth intake (H2), literature ingestion (H3), edge tests on data (H4), a benchmark (H5), simulator inputs (H6), small local models (H7), steward explanations (H8) and the avian graph with habitats (H9).

## 3 Framework and the DPSIR approach

Sources feed one base graph; uses read it and correct it. The base graph holds types of relationships only, and each concept is bound to a CoRE Stack entity type (a micro-watershed or a waterbody). Facts about named places and periods sit outside it, in instance records that point in by id.

![framework · sources, the base graph and its layers, uses, and the correction loop](figures/01-framework.png)

*framework · sources, the base graph and its layers, uses, and the correction loop*

The middle column is the base graph and its two companion layers; facts about places stay in entity-data and point in by id.

### 3.1 Four layers, kept apart

| Layer | Holds | Size today |
| --- | --- | --- |
| `grounded-kg/` | Concepts, edges, contexts, the indicator registry, MWS–waterbody links, a changelog against SEFT | 78 concepts, 157 + 13 edges, 171 indicators |
| `derived/` | SEFT's signals and rules, each traced back to the graph, with sign checks, gaps and a grounding status | 113 signals, 28 MWS and 11 waterbody rules |
| `entity-data/` | Instance records about named places: ground-truth labels, community statements and answers | 145 labels, example community records |
| core-seft data | Per-micro-watershed tables by entity, year and season, with SEFT's derived variables and condition columns | 7 tehsils cached locally; 226 more being added on act4d |

On top of these, KGLens queries the graph, a small data layer (`coredata.py`) serves the tables, and the LLM loop and the browser use both. SEFT's files are read, never changed.

The ownership between SEFT and the KG is now settled for the next release. The KG owns the causal graphs: concepts, edges, signs, contexts and evidence. SEFT owns everything calibrated against ground truth: variables, signals, thresholds, rules, community questions, interventions and schemes. Knowledge-based changes are made in the KG; ground-truth-based changes in SEFT.

### 3.2 DPSIR, SEFT's layout

DPSIR (Drivers, Pressures, State, Impact, Response) is the European Environment Agency's framework for environmental indicators (Smeets & Weterings, 1999). Drivers such as rainfall and markets create pressures such as pumping; pressures change the state of the environment; changed states have impacts on people; and societies respond. Social-ecological systems thinking adds that the same resource sits inside governance and user systems (Ostrom, 2009).

SEFT lays its micro-watershed causal graph out in DPSIR layers. It names impacts "outcomes" and keeps responses in separate files of interventions and schemes. Its 28 rules sit between states and outcomes: each asserts a stress or opportunity condition from signals on state indicators.

| SEFT role | Concepts | Examples |
| --- | --- | --- |
| Driver | 12 | Rainfall, aquifer type, terrain, markets |
| Pressure | 11 | Groundwater extraction, cropping intensity, grazing |
| State | 12 | Groundwater storage, soil moisture, tree cover |
| Outcome (impact) | 11 | Well failure, crop failure, migration |
| Rule condition | 28 | Over-extraction, water-balance deficit, forest fire risk |
| Response | — | Interventions and schemes, outside the graph |

Edges do not follow the layer order. Of the non-observation edges, 23 run from a state to a rule, 19 from a rule to an outcome, 9 from a pressure to a state, 7 from a driver straight to a rule, and 4 from one state to another (for example, groundwater storage to surface water storage).

![DPSIR roles of the 75 MWS concepts · edge counts from grounded-kg/edges.json](figures/02-dpsir.png)

*DPSIR roles of the 75 MWS concepts · edge counts from grounded-kg/edges.json*

Rules sit between states and outcomes, which is why most edges end in or leave a rule condition; 5 more edges run from pressures straight to rules.

### 3.3 Why the graph computes with kinds, not DPSIR roles

DPSIR says what role a variable plays in a policy story; it does not say how the variable changes. Groundwater storage is a stock that changes only through flows; an aquifer type is a fixed context that switches mechanisms on or off. Computing with the graph (propagating a change, testing an edge on data, choosing what to control for) needs that physical type.

So the grounded KG keeps each concept's DPSIR role as a tag (`seft.role`) for provenance and layout, and computes with a **kind**: stock, flow, ratio, event, static context or condition (section 4). Edges likewise get a kind, so that an accumulation into a stock is not confused with a correlation, and a context effect is not confused with a cause.

### 3.4 The waterbody graph

SEFT has no waterbody causal graph: its waterbody knowledge is 11 rules over 20 signals, with waterbody types and water uses. The KG's waterbody graph was added during conversion and is minimal: waterbody storage (a stock), siltation (a flow) and cropping in the zone of influence (a ratio), with 4 edges and 9 observation edges. None of the 11 waterbody rules is grounded yet, because their conditions are not concepts.

Extended with a water balance (section 9.5), it maps naturally onto DPSIR. Drivers are rainfall, the catchment and canal supply; pressures are siltation, encroachment, diversion and withdrawals; state is storage and fill timing; impacts are shortfalls for each use; responses are desilting and repairs. Waterbodies are where the response layer fits best, because works are planned per waterbody.

## 4 Schema

The schema (core-kg 0.1) has six kinds of concept, an indicator registry, five kinds of edge, and two ways for a context to enter an edge. The groundwater core of the micro-watershed graph is the running example.

![The MWS graph tab of the KG browser, with edges and concepts filtered by kind](figures/03-browser-mws.jpg)

*Figure: the MWS graph in the KG browser. Shapes and colours mark concept kinds, line styles mark edge kinds; observation edges and indicators are hidden here.*

### 4.1 Concepts

| Kind | Count | Example | What the kind says |
| --- | --- | --- | --- |
| Stock | 11 | Groundwater storage | Changes only through flows |
| Flow | 17 | Recharge, extraction | A rate into or out of a stock |
| Ratio | 4 | Stage of extraction, cropping intensity | Defined from other concepts |
| Event | 6 | Dry spell, well failure | Happens in some years |
| Static context | 2 | Aquifer type, terrain | Fixed; switches edges on or off |
| Condition | 35 | Groundwater over-extraction | Holds or not; a rule asserts it |

Every concept is bound to an entity type, carries a label and aliases (including Hindi words, such as *bhujal* for groundwater), a review state, and its SEFT origin. Conditions include SEFT's 28 micro-watershed rules and states written as conditions, such as a shallow water table. The record for groundwater storage, as stored:

```json
{ "id": "groundwater_storage", "entity_type": "mws", "kind": "stock",
  "label": "Groundwater storage", "seft": { "node": "S_gw", "role": "state" },
  "aliases": ["groundwater", "water table", "delta G", "groundwater depletion", "bhujal"],
  "review_state": "raw" }
```

### 4.2 Indicators

Indicators are not concepts. They come from SEFT's variable registry, each a formula over CoRE Stack fields with a unit and a resolution, and they attach to concepts only through observation edges. There are 171.

```json
{ "id": "dg_mean", "entity_type": "mws", "label": "Groundwater storage change (mean)",
  "unit": "mm/yr", "expr": "mean(hydro.delta_g)", "seft_file": "knowledge/variables.json" }
```

### 4.3 Edges

| Kind | Count | Example | Meaning |
| --- | --- | --- | --- |
| Mechanism | 71 | Cropping intensity → extraction (+) | A causal process |
| Observation | 63 | Groundwater storage → dg\_mean (+) | An indicator measures the concept |
| Definitional | 18 | Storage → over-extraction (−) | A condition is defined from the concept |
| Accumulation | 4 | Extraction → storage (−) | A flow into or out of a stock |
| Structural | 1 | Rainfall → its variability | One concept is derived from another |

Every edge carries a sign (+, − or unclear), a relation read from the kinds at its two ends (increase leads to increase; holds leads to incidence), a mechanism in words, evidence with its source and method family, SEFT's confidence, flags and a review state. Spatial scope and lag are fields too: all 94 non-observation edges are same-entity today, and no lag is recorded yet. Edge e006, as stored:

```json
{ "id": "e006", "from": "cropping_intensity", "to": "groundwater_extraction",
  "kind": "mechanism", "sign": "+", "relation": "increase_leads_to_increase",
  "mechanism": "Where no canal exists, a second crop is irrigated from wells and borewells.",
  "applies_in": "ctx.canal == 'no_canal'", "context_effects": [], "spatial": "same_entity",
  "evidence": [{ "source": "jain2021", "method_family": "unverified", "stance": "supports" }],
  "confidence_seft": "medium", "seft_edge": { "from": "P_dbl", "to": "P_wells", "sign": "+" } }
```

An observation edge also says what the indicator is good for. o031, from storage to dg\_mean, notes that modelled storage change is biased negative, so it is used only through pooled percentiles.

![Groundwater excerpt of the MWS graph · 11 of 75 concepts](figures/04-kg-excerpt.png)

*Groundwater excerpt of the MWS graph · 11 of 75 concepts*

The excerpt shows each edge kind at work: mechanisms carry drivers into flows, accumulation edges turn flows into the storage stock, a definitional edge defines the over-extraction rule on that stock, and an observation edge ties the stock to a CoRE Stack indicator.

### 4.4 Contexts

A context enters an edge in one of two ways:

- **`applies_in`: the edge holds only there.** e006 holds only where there is no canal; e010, storage to well failure, only in hard rock.
- **A context effect: it changes the edge's strength.** Hard rock amplifies the edge from storage to depth to water, because a given loss of storage lowers the water table three to ten times more where specific yield is 1–3%.

Context classes are SEFT's, defined as expressions over indicators. Rainfall regime, for example, is semi-arid below 900 mm of normalised rainfall, dry sub-humid from 900 to 1,300 mm, and humid above. The dimensions are rainfall, aquifer, canal, terrain, groundwater category and cropping.

Context effects replaced SEFT's modifier edges. Aquifer type does not cause storage to change; it changes how strongly the water level responds. Deprivation does not cause forest loss; it makes the same loss hurt livelihoods more.

### 4.5 Links between graphs, and instance records

`links.json` ties micro-watershed concepts to waterbody concepts: micro-watershed surface water storage is the sum of its waterbodies' storage, and tank siltation the sum over its tanks. Instance records (`entity-data/`) hold facts about named places, pointing into the graph by id. A ground-truth label, for example, names a micro-watershed in Jawhar tehsil and the conditions it confirms or denies.

### 4.6 A rule over the graph

SEFT's rule for groundwater over-extraction, unchanged, reads:

```
trigger = s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater
            or (ctx_no_canal and ctx_no_river) or s_gw_deficit or s_dg_neg_years)
          or (s_gw_deficit and s_dg_neg_years)
```

Its derivation, new in the KG, traces each signal to the condition. The storage deficit signal observes groundwater storage (o033), which defines the condition (e042): a cause, sign consistent. The block stage of extraction observes stage of extraction (o018), which shares a cause with the condition, groundwater extraction, along e090, e007 and e042: indirect evidence, sign consistent. The rule is partly grounded, because its gate on groundwater-using system archetypes has no concept yet.

## 5 Building the graph from SEFT

The first graph is a rewrite of SEFT's causal graph (version 0.3, commit `a77407d`) into the schema, made by a script and a hand-written mapping, with every change logged. SEFT's files are read, never changed.

### 5.1 The transformation

`mapping.json` holds the judgements, written by hand:

- new concepts with their kind and orientation;
- each SEFT node's default target concept;
- per-edge overrides: re-route to a split node, re-sign, change the kind;
- edges to add, and SEFT edges that are really context effects;
- waterbody concepts and their links to micro-watershed concepts;
- the update log that heads the changelog.

`transform_seft.py` then works mechanically:

1. It reads SEFT's causal graph and its micro-watershed and waterbody variable registries.
2. It maps each node to its concept, applies the overrides, and gives every edge an id, a kind, a relation, `applies_in`, context effects, spatial scope, lag, magnitude, evidence and a review state.
3. It turns each node's indicator list into observation edges to the indicator registry, with scale and known biases.
4. It converts SEFT's ground-truth labels into instance records.
5. It stops with a list of errors if a node or edge has no mapping, an override matches nothing, or an accumulation edge does not run from a flow to a stock.
6. It writes a changelog: every split, re-sign, re-route, added edge and flag, each with its reason.

### 5.2 What the transformation found

|  | SEFT 0.3 | Grounded KG (schema 0.1) |
| --- | --- | --- |
| Nodes or concepts | 36 | 75 (47 variables and conditions from nodes and splits; 28 rule conditions) |
| Edges | 87 | 157: 71 mechanism, 18 definitional, 4 accumulation, 1 structural, 63 observation |
| Changes |  | 9 nodes split, 14 edges re-routed, 8 re-signed |

The main finding is that SEFT's outcome nodes have no fixed orientation. `O_rabi` is read as rabi cropped area by one edge and as reduced rabi area by another, so fixing each variable's orientation forced eight re-signs. Splits separate what SEFT merged: `S_gw` became groundwater storage (a stock) and depth to water (its reading); `O_yield` became crop output and crop failure.

The changelog also flags 8 shortcuts into stocks (a cause drawn straight to a stock, hiding the flow between), 2 modifiers drawn as causes, 4 concepts with no edges, and 9 variables with no indicator.

### 5.3 Grounding SEFT's rules

`derive_rules.py` keeps every threshold, trigger and intensity of SEFT's rules unchanged, so each derived rule asserts exactly what SEFT's rule asserts. What it adds is the link back to the graph, so that a rule can be explained, questioned and revised through it.

Each rule asserts one condition concept, and each of its evidence signals is traced in three steps:

1. From the signal's indicator, through an observation edge, to the concept it observes, and what "on" means for it (high or low).
2. From that concept to the condition along the shortest causal path. The concept can be an observed cause, an observed effect, or share a nearby common driver with the condition (a shared cause, at most three edges in all).
3. The product of the edge signs along the path is compared with the signal's direction.

Context signals are matched to the edges' `applies_in` and context effects; system signals to archetypes. A rule is **grounded** when every evidence signal reaches its condition with an agreeing sign and every context is in the graph, **partly grounded** with at least one agreeing link, and **ungrounded** with none.

| Result | Count |
| --- | --- |
| MWS rules grounded / partly / ungrounded | 5 / 15 / 8 of 28 |
| Evidence links that agree in sign | 45 of 82 |
| Links that disagree / reach no concept / find no path / unresolved | 1 / 29 / 5 / 2 |
| Signals whose indicator no concept observes | 39 of 113 |
| Waterbody rules with a condition concept | 0 of 11 |

![The Rules and signals tab: each SEFT rule with its grounding and its signals coloured by how they link to the KG](figures/05-browser-rules.jpg)

*Figure: Rules and signals in the KG browser. Green signals link to the KG directly, amber indirectly, red not at all or with a disagreeing sign.*

Grounded examples are water-balance deficit, irrigation expansion, waterlogging, urban encroachment and forest fire. Each gap is listed in `derived/REPORT.md`. The fix may belong in the graph (a missing edge, context or observation) or in the rule (a signal used against the graph's sign); the report does not decide which. It is the knowledge-gap register that research area B starts from.

## 6 KGLens

KGLens gives two kinds of access to the graph: nine structured queries whose answers another model can read (`kgquery.ask`), and a library of calls that analysis code uses directly (`kglens.KG`). Both read the graph and the derived rules, and both name every indicator by the data column that carries it.

### 6.1 Queries for language models

A query is a JSON object, `{"type": ..., "params": ...}`. Parameters are lenient: a concept can be an id or a phrase ("wells drying up"), a context can be `{"aquifer": "hard_rock"}` or text ("hard rock, no canal"), and unknown parameters are ignored with a warning.

| Query type | Parameters | Answers |
| --- | --- | --- |
| `find_concepts` | text, entity\_type, k | Matching concepts, with labels and aliases |
| `enumerate_causes` | concept, context, hops (1–4) | Causes hop by hop, with net signs and mechanisms |
| `enumerate_outcomes` | concept, context, hops (1–4) | Effects hop by hop, with net signs |
| `explain_link` | source, target, context, max\_hops | Every causal path between two concepts, and its sign |
| `find_confounders` | source, target, hops (1–3) | Other causes of the target, to control or stratify for (Pearl, 2009) |
| `how_to_measure` | concept | Indicators with expression, unit, scale and bias, or the nearest proxies |
| `list_conditions` | about, text, entity\_type | Diagnostic conditions about a concept |
| `describe_condition` | condition | A rule's trigger, signals, thresholds and grounding |
| `describe_contexts` | dimensions, concept | Context classes as expressions over indicators |

Every answer is a `KGAnswer` with three parts:

- **structured parts:** concepts, edges, indicators, rules, contexts and gaps;
- **a note:** Markdown that another model can read, with ids, signs and contexts;
- **resolved:** what each phrase was read as, and the alternatives considered.

Names in a note are bound to core-seft's schema: an indicator is named as its data column, or marked "not in the data". The note ends by saying which concepts cannot be measured, so a code-writing model does not invent a column for them.

Two helpers prepare the prompts. `catalog_text()` and `vocabulary_text()` describe the queries and the concept vocabulary to a planner in about 2,400 tokens. `compose_clarification(answers, limit)` joins the notes into one *KG clarification*, appends every indicator expression and context definition it mentions, and trims it to a share of the model's context window.

### 6.2 A real answer

Asked `{"type": "enumerate_causes", "params": {"concept": "wells drying up", "context": "hard rock, no canal", "hops": 2}}`, KGLens read the phrase as `well_failure` and the context as hard-rock aquifer with no canal. That kept edges e010 and e009, both conditional, in the answer. Abridged:

```
enumerate_causes · 'wells drying up' → well_failure
hop 1  storage (−) e010 [hard rock] · over-extraction (+) e054
hop 2  extraction (−) e007 · ET (−) e009 [no canal] · recharge (+) e088
net    extraction +, ET +, recharge −, storage −
gaps   well_failure, recharge: no indicator
```

Each cause comes with how it is measured: storage by dg\_mean, dg\_share and two more; extraction by irr\_share; evapotranspiration by et\_p\_ratio.

### 6.3 The library for code

Reference scripts and generated code call the graph directly. Every call can take `why="..."` and is logged as a citation, so `report()` ends each run with the list of graph elements its reasoning used.

| Call | Returns |
| --- | --- |
| `suggest(text, k, kinds)` | Ranked concepts, rules and indicators for a phrase |
| `neighbourhood(seeds, direction, hops, kinds, context)` | A subgraph: nodes, edges, paths and gaps; edges whose `applies_in` fails in the context are dropped |
| `upstream(cid, hops)` / `downstream(cid, hops)` | The subgraph in one direction |
| `paths(src, dst)` / `path_sign(edges)` | Causal paths, and their sign (+1, −1 or 0) |
| `measurable(cid)` / `rules_about(cid)` | Indicators near a concept; rules about it |
| `indicator_table(...)` / `add_contexts(...)` | SEFT's indicator expressions compiled to Polars over CoRE data; the `ctx_*` context columns |
| `evaluate_rule(table, rid)` | Whether a rule holds, and its intensity, per micro-watershed |
| `check_sign(...)` / `caveats(...)` / `report()` | An observed association against the expected sign; indicator biases; the citation trace |

`check_sign` compares an observed association with the sign the graph expects and returns agree, disagree or unclear. Appendix B lists the signatures in full.

![The Code generation tab showing question O5 with its KG subgraph and the reference script calling kglens](figures/06-browser-codegen.jpg)

*Figure: the Code generation tab for question O5. The reference script reads CoRE Stack tables through coredata and walks the graph through kglens.KG (suggest, concept, observed\_by, upstream).*

## 7 The LLM loop

`kg_assist.py` answers every question twice, once without and once with the graph, from the same prompts except for the KG clarification. The two answers are then compared, so the effect of the graph can be measured question by question. The user's question goes word for word into every stage's prompt, on both paths.

![Stages of kg_assist · examples/llm/kg_assist.py](figures/07-llm-loop.png)

*Stages of kg_assist · examples/llm/kg_assist.py*

### 7.1 Kinds of question

One model call routes the question into one of four kinds, then deterministic rules correct the call.

| Kind | Code? | Example |
| --- | --- | --- |
| KG only | No | "How does canal access change the way rainfall variability affects cropping intensity?" |
| Data only | Yes, no KG | "How do SC and ST shares and literacy compare across the tehsils of Pune district?" |
| KG + data | Yes, KG-guided | "Farmers in the Krishna basin say their wells dried up early in 2022 despite normal rain. Why?" |
| Out of scope | No | "What will tomato prices be next month?" |

The rules after the call:

- Code needs a named place. Generic words ("upstream micro-watersheds", "semi-arid areas") are not places.
- A data-only question with no place asks for one.
- A KG + data question with no place is answered from the graph, with a request for a place.
- Out of scope is overturned when a missing place has a context profile, or the question names a graph concept by id, label or alias.

The browser marks each example with its kind: KG only, KG + code, or data only. A badge flags a question routed differently from its expected kind.

### 7.2 Places and stand-ins

A cached tehsil, district or state is used as it is, and a basin expands to its cached districts. Any other place gets a **stand-in**: the cached district whose micro-watersheds best match its contexts (rainfall, aquifer, terrain), with the match score reported. The answer must say when it used a stand-in.

Context profiles for uncached places come from `support/places.json` (for example, Nashik: semi-arid, hard rock, undulating) or from the routing call, and stored profiles win. To reduce stand-ins, the cache on act4d is being widened from 7 example tehsils to 233. The first tier covers the places the example questions name (Nashik, Barmer, and the Krishna, Godavari and Cauvery basins). The second adds SEFT's ground-truth districts; the third samples common Indian landscape contexts, from Indo-Gangetic alluvium to Konkan laterite and the north-eastern hills.

### 7.3 Stages

1. **Route** (section 7.1) and **resolve places** (section 7.2).
2. **Plan and query the graph** (with-KG path only): the model plans up to five KGLens queries; their notes become the KG clarification.
3. **Declare**: before writing code, the model declares the tables (place, grain, conditions), up to fifteen columns from the schema, filters, what is not in the data, and up to five steps. The declaration is checked: unknown columns get alternatives, the grain is inferred, and a step that would be flat is flagged.
4. **Write code**: the same system prompt, data documentation, declaration and question for both paths; the with-KG path adds the clarification. Prompts are assembled within a token budget, with sections shrunk in a fixed order.
5. **Check, repair and run** (section 8).
6. **Answer**: each path's answer is written from its own printed output, with the column units and definitions, and the stand-ins used. The with-KG answer must tie each finding to a graph link by id and say what the output cannot test.
7. **Compare**: the reference script runs, and the two answers are compared (section 9.1).

### 7.4 Data access

Generated code reaches CoRE data through `coredata.py`, a thin layer over core-seft. One call returns one Polars table per place and grain (entity, year or season), with SEFT's derived variables and, on request, its condition columns. The schema gives each column a unit, label, definition and grain, and an unknown column raises an error that names the closest alternatives.

### 7.5 Runtime

Runs use qwen2.5:14b through Ollama with a 16k context (Qwen Team, 2024). Every model call logs its timing split: load, prompt processing, generation and queue wait. The server warms the model at start-up and keeps it loaded for 30 minutes, because the first call otherwise waits about 10 seconds behind model loading on a shared GPU.

A FastAPI server serves the browser and a live chat that runs the same loop on a typed question. A static copy of the browser reads recorded runs. The live chat has the same Contrast tab as the recorded examples.

## 8 Code generation: checks, fixes and repair

The loop's aim is that neither path ends with a code error, so that the comparison is about reasoning, not about which path crashed. Small local models write code that often fails: old Polars names, columns that do not exist, the wrong table grain, invented methods. Both paths get the same checks and the same help; only the KG clarification differs.

### 8.1 Static checks before running

`codecheck.static_check` parses the script and checks it without running it.

| Check | Example it catches |
| --- | --- |
| Undefined names; module attributes | `np` used without import; `pl.col_` |
| Methods on Polars types, by introspection of the installed Polars | `Expr.rolling_slope`, `DataFrame.to_list` |
| Call signatures of coredata and Polars functions | `pl.corr(..., min_n=3)` |
| Column names per grain, allowing names the script creates | `dg_trend` read from a year table |
| Condition columns read from a table loaded without them | `groundwater.over_extraction__holds` |
| Places passed to the data layer against the question's places | `cd.table('Godda district')` for a Krishna question |
| String literals in `then()` / `otherwise()` read as column names | `pl.when(...).then('high')` |
| `.dt` / `.str` on the wrong dtype | `.str.contains` on a number |
| **Flat results**: a per-year result computed only from whole-period columns, which repeat in every row | `dg_share` grouped by season |

### 8.2 Running and reading errors

The script runs on real data in a subprocess with a timeout. A traceback is parsed into the failing line and an issue with suggestions, drawn from:

- **the data schema:** close column names, the grain a column lives on, and the columns that vary on a grain. A column's definition points the way: `dg_mean = mean(hydro.delta_g)` points to `hydro.delta_g` by year and `hseas.delta_g` by season.
- **a table of Polars renames:** `with_column` to `with_columns`, `groupby` to `group_by`, `shift_and_fill` to `shift`.
- **introspection and docstrings** of the installed Polars: which type has the method, and the docstring's own example.
- **targeted hints** for recurring mistakes: a DataFrame inside an expression, a column dropped by an aggregation, `.item()` on a plain number, a property called like a method.

A script that ran is checked again for empty tables and flat results. Every issue falls in one of five categories (place or API, grain, column, Python or Polars, result), so failures can be counted.

### 8.3 Fixes that need no model

Before every check, `autofix` applies fixes that need no model, and repeats them until nothing changes, because one fix can reveal the next:

- Polars renames from the table;
- text in `then()` / `otherwise()` wrapped in `pl.lit()`;
- a table moved to the coarsest grain that has the columns read from it, found by tracing the variable back to its data call;
- `conditions=True` added to a table whose condition columns are read;
- names the script creates removed from `cd.need`;
- Series methods on a one-column DataFrame routed through `.to_series()`;
- `pl.count()` with no column turned into `pl.len()`;
- `DataFrame.collect()` removed; `.schema()`, `.columns()`, `.shape()` made properties; `printSchema()` made `print(df.schema)`.

These came first from the logs: in early runs, old Polars names and string literals survived every repair round even when the suggestion named the fix.

### 8.4 The repair loop

Round 0 applies the fixes, checks and runs the script. Later rounds repair from execution feedback, in the manner of self-debugging (Chen et al., 2024). Each further round (two by default) either repairs or rewrites:

![Code check and repair loop · examples/llm/codecheck.py and kg_assist.py](figures/08-repair-loop.png)

*Code check and repair loop · examples/llm/codecheck.py and kg_assist.py*

On the act4d run the with-KG scripts needed 18 repair rounds against 28 without the KG, because the declaration and the KG context name the right columns and grains before any code is written.

- **Repair** when there is a new issue: the model gets the issues with their suggestions, the data API brief, the places, the declared columns and the history of earlier rounds.
- **Rewrite** from the code prompt when the same issue came back or the repairs are used up, listing every problem so far. The rewrite gets one repair of its own.
- **Keep** the last version that ran, if a later round broke it.

A script that ran is repaired only for a place issue, an empty table or a flat result. A grain issue also updates the declaration's tables, so the next prompt carries the right grain. Calls have timeouts and a token cap, so a stuck model cannot stall a run.

The browser shows every round of every example: the issues, their categories, the fixes applied, the exit code and what came next. This is how the checks grew: each came from a logged failure.

## 9 Evaluation

On 27 questions, the answer written with the graph was judged stronger on 18 of the 19 questions the judge scored, with one tie. The gain is in logic and in stating limits, not only in citing ids.

### 9.1 Method

The question set has 22 worked examples in the browser and 27 questions in the batch run. They cover the three kinds of question: KG only (5 examples, such as why groundwater can fall in hard rock in years of normal rain), KG + data (for example, the relationship between groundwater depletion and cropping intensity in the Krishna basin), and data only (for example, social profiles across Pune's tehsils). Most come from a list of steward and analyst questions; the KG-only ones were added to test answers that need no code.

Each example has a hand-written reference script. The graph decided what it computes: which concept, indicator, contexts to stratify by, confounders to hold fixed and sign to expect. Each step is marked with the graph ids it relies on.

`compare_answers.py` runs as the last step of every question and logs two things per answer:

- **Measured:** whether its script ran; the share of its numbers found in its own printed output (or the KG note); flat year or season tables; graph ids cited, and how many are in the note; whether it states what the data cannot show and that a stand-in was used; column overlap with the reference script.
- **Judged:** a model scores both answers blind, in shuffled A/B order, 1 to 5 on grounding, logic, coverage and limits. It sees both outputs, the KG note and the reference output, and says which answer is stronger and why. The approach follows LLM-as-a-judge practice (Zheng et al., 2023).

### 9.2 Results

| Measure | Without the graph | With the graph |
| --- | --- | --- |
| Judged stronger (19 scored questions) | 0 | 18, plus 1 tie |
| Scripts that ran on real data | All | All but 2 (O5, P6), both now fixed automatically |
| Repair rounds, all questions | 28 | 18 |

![Run qwen25-14b-v3 on act4d, completed 8 December 2026 · judge qwen2.5:14b, blind, shuffled A/B](figures/09-judge-scores.png)

*Run qwen25-14b-v3 on act4d, completed 8 December 2026 · judge qwen2.5:14b, blind, shuffled A/B*

On the 9 KG-only questions the gap in grounding is much wider: 1.1 without the graph against 4.3 with it, because an answer from the model's own knowledge has nothing to cite. Repairs differ question by question: on P5 the without-KG script needed 6 rounds against 2, and on E5 4 against 1, while P6 and O2 went the other way.

Number grounding alone does not separate the two paths: both mostly quote their own output. The differences are in choosing the right measures, contexts and confounders, and in saying what the output cannot test.

### 9.3 What the runs exposed

Using the graph shows where it is ignorant. Three gaps came out of the examples:

- **K3, canals and rainfall:** no causal path within four edges from rainfall, monsoon variability, dry spells or drought to cropping intensity, so the graph cannot say how canal access moderates it.
- **K2, upstream irrigation:** the waterbody graph has only siltation as a cause of tank storage, so there is no path from upstream pumping to downstream tanks.
- **E7, soil moisture:** not in the data; the graph knows only proxies, drought weeks (o038) and worst-year kharif sowing (o039).

Routing failures in earlier runs were fixed with deterministic rules (section 7.1): a soil-moisture question sent out of scope, a question about upstream micro-watersheds treated as naming a place, and a basin question sent to ask for a place.

### 9.4 Domain review of the micro-watershed graph

The review at conversion was structural. A second review asked whether the graph says what a hydrologist would say, and found corrections and blind spots. Nothing has been changed yet: each is a proposal to decide (Appendix A, step 1).

| Finding | Kind |
| --- | --- |
| Rainfall does not reach soil moisture or tanks directly | Missing edges |
| Tank recharge exists only per waterbody (w003); KGLens does not follow the links between levels | Missing link |
| Nothing feeds canal seepage, so canal irrigation has no path to groundwater | Missing edge |
| Wells fail only in hard rock (e010), though shallow tubewells in alluvium fail too | Context too narrow |
| Rabi area depends on groundwater even under canals (e011) | Context missing |
| irr\_share observes extraction whether or not a canal irrigates (o017) | Weak proxy |
| e030 runs the wrong way: abandoned fields become scrub, not the reverse | Wrong direction |
| e009 (ET lowers storage) double-counts extraction | Double counting |
| KGLens follows the structural edge rainfall → variability as a causal step | Tool fix |

Blind spots the graph does not cover yet: crop choice (sugarcane, paddy), energy access and power pricing, irrigation return flow, the feedback from depth to pumping cost and deeper drilling, soil as a context, rainfall intensity as distinct from totals, heat, drip irrigation as an intervention, and flows between micro-watersheds.

### 9.5 Domain review of the waterbody graph

The waterbody graph has no water balance. Inflow, evaporation, seepage, withdrawals and spill are missing; inflow has no drivers; siltation has no cause, though SEFT's siltation rule depends on an eroding catchment. Canal supply for canal-fed tanks and groundwater feeding rivers in the dry season are missing too. Water uses are not concepts, waterbody types are not contexts, and none of the 11 rule conditions is a concept. Appendix A (section 1d) lists each proposed change.

### 9.6 Limits

- The graph comes from one source, SEFT, and its review states are mostly raw.
- Edges carry signs, not magnitudes or lags.
- Stand-ins match places by context shares, an assumption the answers must state.
- The judge is the same model family as the writer, so the scores are indicative; a judge from another family is needed.
- The CoRE Stack's modelled storage change is biased negative, so it is used only through pooled percentiles or relative comparisons.

## 10 Future work

The next steps turn the graph from one source and two uses into the shared base the framework describes. They are agreed directions, not yet built; Appendix A gives the full plan.

1. **Domain review and KG 0.2.** Decide each correction and addition for both graphs (sections 9.4 and 9.5), apply them through the mapping, and release core-kg 0.2. From then on, knowledge-based changes are made in the KG, each with its source.
2. **SEFT takes its causal graphs from the KG.** SEFT's `causal_graph.json` splits cleanly: its rules move to a SEFT-owned `rules.json`, and its graph is replaced by a pinned KG release. Only SEFT's validator and its atlas's graph view read the graph today, so the change is contained.
3. **Proposals from the KG to SEFT.** Each KG release proposes new signals, context gates, rules, and community questions; SEFT accepts or rejects them and calibrates the accepted ones on ground truth. The 11 waterbody rules are the first case.
4. **Schema 0.2.** Community observation edges (to SEFT's questions, with likelihood ratios), intervention concepts, edges between micro-watersheds, strength and lag on edges, and the method family of each piece of evidence.
5. **Steward observations in queries.** The planning step also extracts what the user has said ("our wells dried in April"), binds it to a concept and a community question, and passes it to the code and the answer. When a concept that no data measures decides the answer, the loop asks, as SEFT asks its community questions.
6. **Intent, beside kind.** The router gains a second field: what-if and hidden-concept questions are intents that can be answered from the graph alone or from the graph and data.
7. **What-if, hidden concepts and simulation.** Propagation with ambiguity classified; empirical analogues from the panel; inference of hidden concepts with likelihood ratios; and a `suggest_simulation` stage, backed by a registry that maps graph concepts to simulator variables.
8. **Explanations.** A structured explanation per answer that a steward can challenge step by step, in their own language.
9. **Evaluation.** 50 to 100 questions with reference answers, a judge from another model family, and GIS agents as baselines (helper problem H5).

## References

Arnold, J. G., Srinivasan, R., Muttiah, R. S., & Williams, J. R. (1998). Large area hydrologic modeling and assessment part I: Model development. *Journal of the American Water Resources Association, 34*(1), 73–89.

Bonan, G. B., Levis, S., Kergoat, L., & Oleson, K. W. (2002). Landscapes as patches of plant functional types: An integrating concept for climate and ecosystem models. *Global Biogeochemical Cycles, 16*(2), 1021.

Chen, X., Lin, M., Schärli, N., & Zhou, D. (2024). Teaching large language models to self-debug. In *Proceedings of the Twelfth International Conference on Learning Representations (ICLR 2024)*.

Forbus, K. D. (1984). Qualitative process theory. *Artificial Intelligence, 24*(1–3), 85–168.

Hogan, A., Blomqvist, E., Cochez, M., d'Amato, C., de Melo, G., Gutierrez, C., Kirrane, S., Labra Gayo, J. E., Navigli, R., Neumaier, S., Ngonga Ngomo, A.-C., Polleres, A., Rashid, S. M., Rula, A., Schmelzeisen, L., Sequeda, J., Staab, S., & Zimmermann, A. (2021). Knowledge graphs. *ACM Computing Surveys, 54*(4), Article 71.

Kuipers, B. (1986). Qualitative simulation. *Artificial Intelligence, 29*(3), 289–338.

Ostrom, E. (2009). A general framework for analyzing sustainability of social-ecological systems. *Science, 325*(5939), 419–422.

Pan, S., Luo, L., Wang, Y., Chen, C., Wang, J., & Wu, X. (2024). Unifying large language models and knowledge graphs: A roadmap. *IEEE Transactions on Knowledge and Data Engineering, 36*(7), 3580–3599. https://doi.org/10.1109/TKDE.2024.3352100

Pearl, J. (2009). *Causality: Models, reasoning, and inference* (2nd ed.). Cambridge University Press.

Qwen Team. (2024). *Qwen2.5 technical report* (arXiv:2412.15115). arXiv. https://doi.org/10.48550/arXiv.2412.15115

Smeets, E., & Weterings, R. (1999). *Environmental indicators: Typology and overview* (Technical Report No. 25). European Environment Agency.

Van Der Knijff, J. M., Younis, J., & De Roo, A. P. J. (2010). LISFLOOD: A GIS-based distributed model for river basin scale water balance and flood simulation. *International Journal of Geographical Information Science, 24*(2), 189–212.

Wagener, T., Sivapalan, M., Troch, P., & Woods, R. (2007). Catchment classification and hydrologic similarity. *Geography Compass, 1*(4), 901–931.

Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023), Datasets and Benchmarks Track*.

**Project documents and software.** Grounded knowledge graphs repository: [github.com/aaditeshwar/grounded-knowledge-graphs](https://github.com/aaditeshwar/grounded-knowledge-graphs). Research area document v1.1 and canonical schema v0.1: in `docs/` of that repository. SEFT (social-ecological functional types) and core-seft: [github.com/aaditeshwar/social-ecological-functional-types](https://github.com/aaditeshwar/social-ecological-functional-types). SEFT atlas: [act4d.iitd.ac.in/seft/web](https://act4d.iitd.ac.in/seft/web/index.html). KG browser: [act4d.iitd.ac.in/grounded-kg/browser](https://act4d.iitd.ac.in/grounded-kg/browser/). CoRE Lens documentation: [apoorvakashyap.github.io/core-lens](https://apoorvakashyap.github.io/core-lens/).

## Appendix A: Plan for next steps

This appendix reproduces `docs/plan-next-steps.md` from the repository as of 9 December 2026. Nothing in it has been built yet; rule and KG changes in it are proposals to discuss before they are made.

The KG is the shared base. LLM querying and code generation is one use of it; SEFT's rules and signals are another; what-if analysis, hidden-concept inference, explanations and simulation specifications are further uses. Each use owns its own downstream artefacts and reads the KG at a pinned version.

**SEFT–KG separation.** The KG owns the causal graphs (micro-watershed and waterbody): concepts, edges, signs, contexts and evidence. SEFT owns everything downstream that is calibrated against ground truth: variables, signals, thresholds, rules, questions, interventions and schemes. Knowledge-based changes are made in the KG. Ground-truth-based changes are made in SEFT. Each KG release comes with proposals for enhancing SEFT's rules and signals (step 2b).

| # | Step | Depends on | Size |
| --- | --- | --- | --- |
| 1 | Domain review of both graphs (corrections and additions) and KG release 0.2 | — | M |
| 2 | SEFT takes its causal graphs from the KG | 1 | M |
| 2b | SEFT rules and signals enhanced from the updated graphs | 1, 2 | M |
| 3 | Schema 0.2 additions shared by steps 4–7 | 1 | M |
| 4 | Steward observations in queries | 3 | M |
| 5 | Hidden concepts as a capability | 3, 4 | L |
| 6 | What-if as a capability | 3 | L |
| 7 | `suggest_simulation` and a simulator registry | 3, 6 | M |
| 8 | Explanations as a capability | 4–6 | M |

Sizes are rough: S is a session or two, M a week of sessions, L several weeks including evaluation.

### A.1 Domain review of both graphs and KG release 0.2

The first KG was derived from SEFT 0.3 (commit `a77407d`) with a structural review: splits, re-signs, re-routes and flow shortcuts, all in `grounded-kg/CHANGELOG.md`. The second review (December 2026) checks both graphs against domain knowledge. It looks for two things: corrections (what the graph says wrongly) and additions (blind spots: what it does not say). Each finding needs a decision before it is made.

#### 1a. Micro-watershed graph: corrections

| Finding | Proposed change |
| --- | --- |
| Rainfall reaches soil moisture and tanks only through variability | Add rainfall → soil moisture (+) and rainfall → surface water storage (+) |
| Tank recharge exists only per waterbody (w003); KGLens does not follow the MWS ↔ waterbody links, so a question about MWS surface water never reaches groundwater | Let KGLens traverse `links.json`, or add the MWS-level edge surface water storage → groundwater recharge (+), stronger in hard rock |
| Nothing feeds canal seepage, so canal irrigation has no path to groundwater | Add canal inflow → canal seepage (+) |
| e010: wells fail only in hard rock | Make it unconditional, with hard rock as an amplifying context effect |
| e011: rabi area depends on groundwater even under canals | Gate it on no canal, or weaken it where a canal exists |
| o017: irr\_share measures extraction whether or not a canal irrigates | Gate it on no canal |
| e030 runs the wrong way | Reverse it: farmland abandonment → commons vegetation (scrub) |
| e038 uses alluvial aquifer as a stand-in for floodplain | Use a terrain or floodplain context, or record it as a gap |
| e009 (ET lowers storage) double-counts extraction | Keep only rain-fed ET not met by pumping, or drop it |
| o031 uses the change in storage to observe storage itself | Mark it as observing the trend, so sign checks compare against the change |
| KGLens follows the structural edge rainfall → variability as a causal step | Skip structural edges in path searches |

#### 1b. Micro-watershed graph: blind spots (additions to consider)

| Missing | Why it matters | Data hook |
| --- | --- | --- |
| Crop choice (sugarcane, paddy, other water-intensive crops) → extraction | Cropping intensity alone misses the biggest driver of demand | Crop-type layers where CoRE Stack has them; else a community question |
| Energy access and power pricing → extraction | A main reason pumping continues after water levels fall | Context or community question |
| Irrigation return flow → recharge, especially under canals and paddy | Explains rising water tables in canal commands | Canal context, paddy share |
| Depth to water → pumping cost → extraction, and → deeper drilling | The feedback that turns decline into a race to the bottom | Hidden; community question on well depth |
| Soil texture and depth as a static context for recharge and soil moisture | Same rainfall, very different infiltration | Soil layers, if available |
| Rainfall intensity and extreme events (distinct from totals) → runoff, erosion, floods, tank inflow | Totals hide the events that do damage | Daily rainfall |
| Temperature and heat → ET and crop stress | Warming raises demand even at the same rainfall | Temperature layers |
| Irrigation efficiency (drip, sprinkler) as an intervention → extraction | A common scheme with a contested net effect (rebound) | Scheme records |
| Upstream → downstream flows between micro-watersheds | Check dams and diversions upstream change what arrives below | Drainage network (schema 0.2) |

#### 1c. Waterbody graph: what exists

SEFT has no waterbody causal graph: its waterbody knowledge is 11 rules over 20 signals, with waterbody types (`types.json`) and water uses (`roles.json`). The KG's waterbody graph was added by the transform and is minimal:

- 3 concepts: waterbody storage (stock), siltation (flow) and cropping intensity in the zone of influence (ratio);
- 4 edges: siltation → storage (−), storage → zone-of-influence cropping (+), storage → MWS groundwater recharge (+), MWS groundwater storage → waterbody storage (+);
- 9 observation edges.

None of SEFT's 11 waterbody rules asserts a condition that is a KG concept, so all 11 are ungrounded.

#### 1d. Waterbody graph: corrections and blind spots

| Finding | Proposed change |
| --- | --- |
| No water balance: inflow, evaporation, seepage, withdrawals and spill are missing | Add flows: catchment inflow (+), evaporation (−), seepage (− storage, + recharge, replacing the direct w003), irrigation and livestock withdrawal (−), spill |
| Inflow has no drivers | Rainfall (+), catchment runoff ratio and land cover, catchment size, upstream structures and diversions (−) |
| Siltation has no cause, though `wb.siltation` uses an eroding-catchment context | Add MWS erosion risk → waterbody siltation (+) |
| Encroachment exists only as an MWS concept with no indicator | Add waterbody encroachment → storage capacity (−); a community question observes it |
| Canal-fed tanks: canal supply is missing (`wb.canal_tail_shortfall`) | Add canal inflow → waterbody inflow (+), with tail position as a context |
| River reaches: baseflow from groundwater is missing (`wb.river_dry_season_loss`) | Add groundwater storage → river dry-season flow (+); groundwater stress as context |
| Water uses (irrigation, livestock, fishery, domestic, recharge) are not concepts | Add them as impact concepts, with SEFT's roles as the observation of each use |
| Waterbody types are not contexts | Add type (tank, check dam, farm pond, canal-fed, river reach) as a static context, so edges can hold only for some types |
| The 11 rule conditions are not concepts | Add them as conditions (inflow shortfall, poor retention, sudden loss, drought failure, irrigation underuse, and so on), each defined from the flows above |
| w002 (storage → zone-of-influence cropping) holds for every waterbody | Gate it on the irrigation role or on a command area |
| Siltation is observed by the late-to-early fill ratio (o069, o070), which also moves with rainfall timing and withdrawals | Mark it as a weak proxy; check it against desilting records |

#### 1e. Is the waterbody graph DPSIR-style?

Not as built. SEFT's waterbody knowledge is not a graph, and the KG's waterbody concepts carry no DPSIR role. Once extended as in 1d, it maps naturally onto DPSIR:

- **Drivers:** rainfall, catchment land cover and size, aquifer, canal supply.
- **Pressures:** siltation, encroachment, upstream diversion, withdrawals, nearby pumping.
- **State:** storage, retention, fill timing.
- **Impacts:** shortfalls for each use (irrigation, livestock, fishery, recharge).
- **Responses:** desilting, inlet and bund repair, fencing, from SEFT's waterbody schemes, as intervention concepts (schema 0.2).

As in the micro-watershed graph, the DPSIR role would be a tag; the kinds (stock, flow, condition) are what the KG computes with. Waterbodies are where the response layer is most natural, since works are planned per waterbody.

**Deliverables**

- `grounded-kg/review/2026-12-domain.md`: each correction and addition for both graphs, the decision and the reason.
- A KG commit applying the agreed changes, through `mapping.json` overrides, so the transform still reproduces the graph from SEFT plus overrides.
- Re-run `derive_rules.py`. The grounding report shows which SEFT rules changed status.
- Tag `core-kg-0.2`.

From this release on, knowledge-based changes are made in the KG, and each change records its source (literature, review, data test or steward statement).

### A.2 SEFT takes its causal graphs from the KG

#### Ownership

| Element | Owner | Why |
| --- | --- | --- |
| Concepts, kinds, mechanism and other edges, signs, contexts on edges, evidence | **KG** | Knowledge: changes come from literature, review, data tests and statements |
| Variables (indicator formulas), signals, thresholds, rules (`stresses`), intensities, archetypes, community questions and likelihood ratios, interventions, schemes, notes | **SEFT** | Calibrated against ground truth and used in the atlas |
| Derivation of each SEFT rule from the KG (grounding) | **KG repo**, run against SEFT's rules | It checks rules against knowledge |

The open question is indicators and contexts. Their formulas and thresholds are SEFT's, but KG observation edges and `applies_in` refer to them. Proposal: SEFT keeps the definitions, and the KG refers to them by id, with a pinned copy for KGLens. Revisit if a second consumer needs to change them.

#### What is in SEFT's causal\_graph.json today

- `nodes` (36) and `edges` (87): the graph. Read only by `seft/validate.py` and the atlas's graph view (`web/index.html`, the graph page and node pages).
- `stresses` (28 rules), `confidence_scale` and `evaluation` (the description of how rules are evaluated): read by the pipeline, rescoring and priority code (`seft/stresses.py`, `pipeline.py`, `rescore.py`, `priority.py`); ground-truth checking and export (`groundtruth.py`, `export.py`); core-seft (`core_seft/session.py`, `report_sections.py`); `tools/groundtruth_whatif.py`; and the atlas.
- No other knowledge file refers to node ids. Each rule refers to its node through `stress.node`.

So the file splits cleanly into a graph part and a rules part.

#### Refactoring steps in SEFT

1. **Split the file.** `knowledge/rules.json` gets `stresses`, `confidence_scale` and `evaluation`, unchanged. Each rule gains `concept`, the KG condition id, from `mapping.json`'s node targets; `node` stays for one release, then goes.
2. **Vendor the graph.** `knowledge/graph/` holds a pinned KG release: concepts, edges, waterbody concepts and edges, links, and the context and indicator references. It also holds a SEFT-shaped projection, `graph/seft_view.json`: nodes with DPSIR role and kind, and edges with kind, sign, contexts and mechanism, for the atlas. `knowledge/manifest.json` records `kg_version`, the KG commit and a checksum. The waterbody graph is new to SEFT: today `knowledge/waterbody/` has rules and signals but no graph.
3. **A pull tool.** `tools/pull_kg.py --version core-kg-0.2` copies a release into `knowledge/graph/`, checks the checksum and runs validation. It never edits the KG.
4. **Loaders.** `load_graph()` becomes `load_rules()` in `seft/stresses.py` and its callers. For one release, `load_graph()` stays as a shim that returns `{nodes, edges}` from the projection together with `stresses` from `rules.json`, so nothing downstream breaks.
5. **Validation.** `seft/validate.py` checks that every rule's `concept` is a condition in the pinned KG; that every signal's variable is an indicator the KG observes, or is listed as unobserved; and that the KG's derivations of SEFT's rules load, with ungrounded rules reported as warnings, not errors.
6. **The atlas.** The graph view draws the KG projection: kinds, DPSIR role as layout, contexts on edges, observation edges to indicators. Node pages show mechanisms and evidence; rule pages show each rule's derivation and grounding status.
7. **Retire `seft/kg/`.** The transform and mapping move to the KG repository's history. SEFT keeps only the pull tool.
8. **Release.** Bump the knowledge pack to 0.6.0. core-seft's API is unchanged; its schema gains the KG version.

#### Keeping the two in step

- **A KG release** lists the SEFT rules whose derivation it touches, with the grounding changes, so a SEFT maintainer can see which rules to look at.
- **A SEFT rule change** (from ground truth): the KG repo re-runs grounding against the new rules. A rule that becomes ungrounded is a prompt to ask whether the KG lacks an edge.
- **A new SEFT node** no longer exists. A concept SEFT needs is requested from the KG.
- **Blame for a ground-truth disagreement** (research area B) uses the derivation: a threshold or signal is a SEFT change; an edge, sign or context is a KG change.

### A.3 SEFT rules and signals enhanced from the updated graphs (step 2b)

With the separation in place, an updated graph is a source of proposals for SEFT. It never changes SEFT directly: SEFT decides with ground truth.

**What a KG release proposes** (in `grounded-kg/review/seft-proposals-<version>.md`):

- **New signals:** a new observation edge (for example, crop-type share observing water-intensive cropping) suggests a signal on that indicator, with a direction taken from the edge's sign.
- **New or changed context gates:** a changed `applies_in` (e011 gated on no canal) suggests adding that context signal to the rules that rely on the edge.
- **New rules:** a condition concept with a clear derivation and no SEFT rule (for example, the waterbody conditions in 1d, or deeper drilling from depth and pumping cost) suggests a rule. The proposal gives its derivation; SEFT writes the trigger and the thresholds.
- **Rules to revisit:** a rule whose grounding status changed, or whose signal now disagrees in sign with the graph.
- **Community questions:** a hidden concept with no question suggests one (encroachment, crop failure).

**How SEFT takes them up.** A SEFT maintainer accepts, edits or rejects each proposal, and calibrates the accepted ones on ground truth (`config/groundtruth/`). The KG repo then re-runs grounding against the new rules. The waterbody rules are the first case: once 1d adds their conditions and flows, all 11 can be grounded, and their contexts (eroding catchment, canal tail, groundwater stress) become edges rather than ad hoc gates.

### A.4 Schema 0.2 additions

Several capabilities need the same additions, so they are made once.

| Addition | Used by | What it is |
| --- | --- | --- |
| Community observation edges | 4, 5 | Edge kind `community_observation`: concept → a SEFT community question option, with SEFT's likelihood ratio and the question id |
| Intervention concepts | 6, 7 | Kind `intervention`, from SEFT's `interventions.json`, with mechanism edges to the flows and stocks they change (check dam → recharge +, surface water storage +, downstream inflow −) |
| Cross-entity edges | 6, 7 | `spatial: upstream_to_downstream` along the drainage network, and MWS ↔ waterbody where they are not already linked |
| Edge strength and lag | 6 | `strength` (weak, moderate, strong) and `lag` (within a season, 1–3 years, longer), each with its source; null until known |
| Hidden-concept marker | 5 | Computed, not stored: a variable with no indicator. KGLens lists them with their evidence channels |
| Evidence method family | 1, 7 | Each evidence item says literature, review, data test, steward statement or process model, so one simulator run twice counts once |

Each addition gets a schema note in `docs/`, a validator check in the transform and KGLens support.

### A.5 Steward observations in queries

**Principle.** The step that finds the focal concepts also finds what the user has told us, and passes it on. It is the same idea as core-seft's re-evaluation of rules from community answers, applied to the LLM loop. Observations come from the question itself where the model can find them. Where a hidden concept decides the answer and nothing was said about it, the loop asks, as SEFT asks its community questions.

**Changes to the loop**

1. **Planning.** The planner's output gains `observations`: a list of `{text, concept, value or direction, place, period, certainty}`. A new KGLens query, `bind_observation`, resolves each one to a KG concept; where one exists, to a community question option (through the community observation edges), with its likelihood ratio; and to the indicator it would be compared with, if any.
2. **Asking.** If the answer depends on a hidden concept that has a community question, and the user said nothing about it, routing adds a follow-up question, as it does now when a place is missing. The answer is still given, together with what would change it.
3. **Declaration and code.** The declaration gains an `observed` block. The code receives observations as named constants (`OBS_well_failure = True`, place, period) and is expected to use them: stratify by them, compare them with the data, or weigh a rule with them. The checker adds a warning when a declared observation is never used.
4. **Conditions.** For a condition with a community observation edge, the posterior is the rule's data-based prior times the likelihood ratio of each answer, as SEFT's `questions.json` assessment does. A small helper in KGLens makes this one call.
5. **Disagreement.** When an observation disagrees with the data (the data says storage is stable but wells failed), the answer says so and names the likely reasons: indicator bias, a missing edge or the wrong context. The run log gets a `kg_feedback` entry for review. There is no write-back.
6. **Answer and judge.** The answer must say which observations it used. The judge gains a criterion: "uses the user's observations correctly". The no-KG run gets the same question text, so the comparison stays fair.

**Evaluation.** Add examples whose questions carry observations, taken from SEFT's community answer examples and ground-truth pathways. Measure extraction precision and recall of observations; whether the answer changes in the right direction with and without the observation; and how often the follow-up question is the most informative one.

**Why it matters.** Simulators and the code loop both run well on data already in the CoRE Stack. What they cannot see is what stewards know: well depth, failure, deeper drilling, crop failure, migration, debt. The KG says exactly which concepts are hidden, which observation would reveal each, and how much it is worth. That makes the steward's knowledge a first-class input rather than context.

### A.6 Hidden concepts as a capability

A hidden concept is a variable with no indicator: today well failure, recharge, depth to water, crop yield and failure, migration, deeper drilling, canal seepage, tank siltation and encroachment. Inferring one is abduction over the graph.

**Evidence channels per hidden concept** (from the KG): measurable causes upstream; measurable symptoms downstream; rules that assert it or stand in for it; community questions that observe it (from A.4); later, indicator species and habitats (research area D3).

**New KGLens query.** `infer_hidden(concept, context)` returns the channels, each with the indicator or question, the expected sign, the path and its contexts, and a likelihood ratio where one is known.

**Code generation.** For questions with the intent `hidden` and the kind `kg_and_data`, the code:

1. computes each data channel for the place;
2. combines the channels: prior from SEFT's base prior, likelihood ratios from SEFT's scale or estimated from ground truth, and treating channels on the same path as one, so a cause and its own effect are not counted twice;
3. reports likely, possible or unlikely with an interval, and the competing explanations;
4. names the next question that would most change the answer (research area D2).

**Calibration.** Against SEFT's ground-truth pathways (`config/groundtruth/`) and held-out community answers. Hide an observed indicator on purpose and check that it is recovered.

**Later.** Ranking competing explanations properly (abduction over sets of causes), and the avian graph for habitat concepts.

### A.7 What-if as a capability

Built in levels, each useful on its own.

**Level 1: propagation (signs).** A KGLens query, `what_if(change, context, targets, hops)`, where `change` is a concept or intervention and a direction. It returns each target's net effect, classified as determinate, ambiguous (opposing paths), unclear (an edge of unclear sign), gated off (an edge does not hold in this context) or out of reach, and the feedback loops on the way with their sign. The router marks the question's intent as `what_if` (A.10); its kind stays `kg_only`, or becomes `kg_and_data` for level 3. The answer must state the ambiguity rather than resolve it by guessing.

**Level 2: interventions and space.** Intervention concepts and upstream-to-downstream edges from A.4, so "a check dam upstream" has a path to a downstream micro-watershed.

**Level 3: empirical analogues.** A code route that answers a what-if from data: find micro-watersheds that went through the change (cropping intensity rose, or a structure was built) and comparable ones that did not; match on the KG's confounders and the contexts where the edges hold; compare outcomes. This needs only what exists now: KGLens gives what to match on, core-seft gives the panel. It is the bridge between signs and simulation.

**Level 4: magnitudes and lags.** Fill `strength` and `lag` from literature, from data tests on the panel by context (helper problem H4) and from simulations (A.8). Propagation then reports orders of magnitude and timing where they are known.

**Evaluation.** A what-if benchmark with reference answers (helper problem H5); agreement with empirical analogues; later, agreement with simulation runs.

### A.8 suggest\_simulation and a simulator registry

**When it runs.** As a stage after the answer, only when the answer is ambiguous in a way a simulator could resolve: an edge of unclear sign on a decisive path; opposing paths; a what-if that needs magnitudes; or a hidden hydrological concept that decides the answer. Or when the user asks. It does not run after every answer; the trigger comes from the propagation result (A.7) or from the run's cited edges.

**What it returns: a `SimulationSpec`.**

- The question it would settle, and the edges or concepts it targets.
- The simulator, and why that one.
- Variables: the inputs to perturb (scenario) and the outputs to read, each mapped to a KG concept, with units and how to aggregate from the model's units (HRU, sub-basin) to the micro-watershed.
- The scenario: baseline and change (land use, an intervention, a climate perturbation).
- Sampling: context strata (aquifer, canal, terrain), with candidate micro-watershed ids chosen by code from core-seft.
- The inputs needed, which CoRE Stack layers provide them, and which are missing.
- How the result returns: as evidence of method family "process model" on the named edges, possibly splitting a context.

**The registry.** A new file, `grounded-kg/simulators.json`, with one entry per simulator: SWAT or SWAT+, VIC, MODFLOW, LISFLOOD, and a crop model such as APSIM or DSSAT. Each entry gives the scale and time step; inputs and the CoRE Stack layers that can provide them; outputs; parameters tied to KG contexts (for SWAT, aquifer type informs the groundwater delay and baseflow recession parameters); and how interventions are represented (a check dam as a pond or reservoir object, a plantation as a land-use change).

A concept map links each KG concept to a simulator variable, with unit and aggregation: recharge to SWAT groundwater recharge, ET to actual ET, storage to shallow aquifer storage, soil moisture to soil water, crop yield to the crop model's yield. Variable names are to be checked against the model version used. Concepts no simulator represents (migration, debt, distress sale) are listed as such, so the spec says what the simulation cannot settle (research area C4).

KGLens gains `suggest_simulation(question or edges, context)`. Building the SWAT input pipeline itself is helper problem H6.

### A.9 Explanations as a capability

**What exists.** For analysts, in English: every with-KG answer cites edges and rules; every SEFT rule has a derivation; the KG clarification explains paths and signs. That is raw material, not yet a capability.

**What to add**

1. **A structured explanation object** per answer: claim → the edges and rules it rests on → the data values or observations that support it → the contexts in which it holds. It is built from the run's citations and the code's outputs, rendered in the browser, and each step can be challenged.
2. **Challenges.** A steward who disputes a step creates a community statement against that edge or rule, in the instance format that already exists (`entity-data/community_statements`). This feeds A.1's review and research area B. It is stored with the run; there is no write-back to entity-data until an intake process exists (helper problem H2).
3. **Explaining ambiguity.** When the answer is "it depends" or "the graph does not know", say on what, and what would settle it (A.5's question, or A.8's simulation).
4. **Steward language** (helper problem H8): plain-language and Hindi or Marathi versions generated from the structured object, using the KG's aliases as a glossary, tested with stewards for understanding, trust and useful challenges.

### A.10 Routing: kind and intent

What-if and hidden concepts are not new route kinds. The router's `kind` (`kg_only`, `data_only`, `kg_and_data`, `out_of_scope`, plus `needs_place`) says which resources answer the question: the KG, the data, or both through code. What-if and hidden-concept questions cut across that:

| Intent | `kg_only` | `kg_and_data` |
| --- | --- | --- |
| `what_if` | Sign propagation: what follows from a change, in a kind of place | Empirical analogues: places that went through the change, matched on confounders |
| `hidden` | The evidence channels for a hidden concept, in general | Inference for a named place, from data channels and observations |
| `why`, `relate`, `where`, `describe` (today's questions) | As now | As now |

So the router gains a second field, `intent`, next to `kind`. The kind still decides whether code is written, and which place checks apply. The intent decides which KGLens queries the planner reaches for (`what_if`, `infer_hidden`, `bind_observation`), the answer template (state ambiguity for what-if; give likely, possible or unlikely and the next question for hidden concepts), the extra checks, and whether `suggest_simulation` may run after the answer. Observations (A.5) are not an intent: any question can carry them. The browser's question-type badges stay as they are (they show the kind); the intent is shown beside them.

### A.11 Order of work

1. Step 1 (review decisions with the project lead, for both graphs), then step 2 (SEFT refactor) and step 2b (proposals to SEFT), because every later step should build on the KG that SEFT also uses.
2. Step 3 (schema 0.2), then step 4 (observations), which also gives step 5 its community channels.
3. Step 6, levels 1 and 3, and step 7, which share the ambiguity detection.
4. Step 5 and step 8, with evaluation against ground truth and stewards.

## Appendix B: KGLens reference and the example questions

### B.1 kglens.KG

The library that analysis code uses. Calls marked *cited* record the element in the run's trace; `report()` lists them.

| Signature | Returns |
| --- | --- |
| `concept(cid, why="")` / `edge(eid, why="")` / `rule(rid, why="")` | The element, cited |
| `cite(ref, why="", kind=None)` | Records that the run relied on an element, and returns it |
| `into(cid, why="")` / `out_of(cid, why="")` | Causal edges into or out of a concept, cited (observation edges excluded) |
| `observed_by(cid, why="")` | Observation edges from a concept to its indicators, cited |
| `paths(src, dst, max_hops=4)` | All simple causal paths from src to dst |
| `path_sign(edges)` | Product of edge signs: +1, −1, or 0 if any sign is unclear |
| `suggest(text, k=5, kinds=("concept", "rule", "indicator", "edge"), entity_type=None, scorer=None)` | Candidate entry points for a phrase, best first |
| `neighbourhood(seeds, direction="up", hops=2, edge_kinds=..., signs=None, context=None, keep_conditional=True, exclude_flags=(), min_confidence=None, ...)` | A `Subgraph` within `hops` edges of the seeds; edges whose `applies_in` fails in `context` are dropped |
| `upstream(cid, hops=1, **kw)` / `downstream(cid, hops=1, **kw)` | Causes or effects within `hops` |
| `drivers_of(cid, hops=4)` / `effects_of(cid, hops=4)` | Root causes; end effects |
| `measurable(cid, hops=2, direction="both")` | The nearest concepts that have an indicator, with their observation edges |
| `rules_about(cid)` | Derived rules that assert the concept or use it in their derivation |
| `indicator_table(annual, static, indicator_ids, key="mws_id", year="year", why="")` | One row per entity, each indicator computed from its registry expression |
| `add_contexts(table, dims=("aquifer", "rainfall", "terrain", "canal"))` | The table with `ctx_<dim>` context columns |
| `grade_signal(table, sid)` | SEFT's grading: 0 below threshold, 0.5 at it, rising to 1 at the severe threshold |
| `evaluate_rule(table, rid, why="")` | The table with `<rule>__holds` and `<rule>__intensity` |
| `inputs_for(*rids)` | Indicators and context dimensions the rules' signals need |
| `explain(rid, on_signals)` | Sentences from a rule's derivation for the signals that fired |
| `check_sign(observed, edges, label="")` | Agree, disagree or unclear, against the sign the graph expects |
| `caveats(*obs_edge_ids)` | Known biases and scale mismatches on observation edges |
| `report()` | Every element the run relied on, in order of first use |

A `Subgraph` offers `node_ids(kind, hop, seeds)`, `edge_ids(conditional)`, `paths(to)`, `indicators(nodes)`, `gaps()` (concepts no indicator observes), `rules()`, `context_dims()`, `cite(why)`, `table()` and `show()`.

### B.2 kgquery

| Signature | Returns |
| --- | --- |
| `ask(kg, {"type": ..., "params": {...}})` or `ask(kg, "enumerate_causes", concept=...)` | A `KGAnswer` (section 6.1 lists the nine types) |
| `compose_clarification(kg, question, answers, max_chars=16000)` | One Markdown note from several answers, with every definition they rely on |
| `catalog_text()` / `vocabulary_text(kg, aliases=3, entity_type=None, rules=True)` | The query catalogue and the concept vocabulary for a planner's prompt |
| `resolve_concept(kg, ref, entity_type=None)` / `resolve_context(kg, spec)` | A concept id for an id or phrase; `{dimension: class}` from a dict, list or text |
| `heuristic_params(kg, qtype, question)` | Query parameters by string matching, for planners that only pick types |
| `set_binding(schemas)` / `binding()` | Bind notes to the data schema, so indicators are named by their columns |
| `data_section(kg, answers)` | Where each name the answers rely on lives in the data |

### B.3 The example questions

Twenty-two worked examples, each with a hand-written reference script and recorded runs. Kind is the expected route.

| Id | Kind | Question |
| --- | --- | --- |
| D1 | Data only | How do Scheduled Caste and Scheduled Tribe shares and literacy compare across the tehsils of Pune district, and is literacy lower where the Scheduled Tribe share is higher? |
| E1 | Data only | Detect long-term anomalies in groundwater depletion trends for microwatersheds in Nashik using seasonal decomposition. |
| E3 | KG + code | In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade? |
| E5 | KG + code | We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions. |
| E6 | Data only | Which villages in Nashik district have the lowest access to surface water during the dry season? |
| E7 | KG + code | Show me the trend in soil moisture across microwatersheds in the Deccan plateau over the last 5 years. |
| K1 | KG only | Why can groundwater keep falling in hard-rock, semi-arid micro-watersheds even in years of normal rainfall? |
| K2 | KG only | What happens to tanks, wells and farming downstream when farmers in upstream micro-watersheds expand rabi irrigation from groundwater and tanks? |
| K3 | KG only | How does access to canal irrigation change the way rainfall variability affects cropping intensity? |
| K4 | KG only | Which indicators would show that a micro-watershed is heading towards agricultural drought, and which conditions does the system use to diagnose it? |
| K5 | KG only | Is the link between forest cover and groundwater recharge causal, or could something else explain why forested micro-watersheds seem to have better groundwater? |
| N3 | Data only | Find all over-exploited microwatersheds in Nashik. |
| N7 | Data only | What was the average precipitation during the monsoon months in the Cauvery basin over the last five years? |
| O2 | KG + code | Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention. |
| O3 | KG + code | Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why? |
| O5 | KG + code | Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened? |
| P1 | KG + code | Is there a relationship between groundwater depletion and cropping intensity across microwatersheds in the Krishna basin? Report the strength and significance of the relationship. |
| P2 | Data only | How much have groundwater levels changed in Nashik between 2018 and 2023? Which areas have improved and which have declined? |
| P3 | KG + code | Do microwatersheds with steeper terrain have significantly different cropping intensity than those with gentle slopes in Nashik? |
| P5 | KG + code | Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season? |
| P6 | KG + code | For each tehsil in Nashik district, what is the average groundwater level across its microwatersheds, and which tehsil is most at risk? |
| P7 | Data only | Compare surface water availability between the kharif and rabi seasons over the past decade for microwatersheds in Barmer. Has the gap between seasons changed over time? |
