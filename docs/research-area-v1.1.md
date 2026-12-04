# Grounded Knowledge Graphs for Landscape Diagnosis and What-if Analysis: A Research Area

Dec 4, 2026

## Summary

This research area builds one **grounded knowledge graph** of how landscapes work (hydrology, climate, ecology and the social processes around them) and uses it to diagnose stresses, answer what-if questions, write analysis code and decide what to simulate. The graph is not an end in itself. It is the shared layer through which literature, process simulations, CSO case reports, community knowledge and CoRE Stack data \[1\] become comparable, testable and revisable.

The work starts from what exists. SEFT \[2\] already holds a curated causal graph of 36 nodes and 87 edges, 28 diagnosis rules and ground truth for 13 pathways; CoRE Insights \[3\] compiles literature into evidence cards and tuned signal expressions; WaterKG \[4\], a land–atmosphere RAG \[5\] and an avian knowledge graph \[6\] show how such graphs can be extracted from papers and trait databases; and a CSO case-study taxonomy \[7\] supplies labels of where stresses occur. A canonical schema (companion document) now gives these one vocabulary, and SEFT's graph has been transformed into it.

The area asks four kinds of question:

1. **Specification:** how to represent context-dependent, entity-grounded mechanisms precisely enough to compute with, without turning the graph into a process model.
2. **Construction:** how to build and merge graphs from papers, LLM knowledge, trait databases, CSO reports, community statements and data, keeping track of what each source can and cannot vouch for.
3. **Use:** how to compile the graph into diagnosis rules, code, what-if answers and simulation specifications, and when to hand a question to a simulator.
4. **Revision:** how new ground truth, papers and simulation results should change the graph or the artefacts derived from it, and how to tell which.

The document closes with four research areas, nine helper problems, the shared infrastructure they rely on, and a suggested split into projects and thesis chapters.

## Why this matters

Communities and stewards using the CoRE Stack ask questions such as: why are wells failing here, will new ponds help, and who will benefit if they do? Answering them well needs mechanisms, not just indicators. Process simulators such as SWAT \[12\], LISFLOOD \[13\] and WRF \[14\] encode mechanisms rigorously, but they need complete inputs at their grid resolution, for the processes they encode. Real planning runs into three kinds of incompleteness that simulators cannot absorb on their own.

| Incompleteness | Example | What a simulator does | What the graph adds |
| --- | --- | --- | --- |
| **Inputs** known at the resolution of local knowledge, not of the grid | A steward knows the uplands grow cotton and the lowlands kharif paddy; LISFLOOD needs a crop map per pixel | Treats the unknown as uncertainty and runs an ensemble over plausible maps, often giving bounds too wide to act on | Answers at the resolution the knowledge exists; says which unknown matters most and asks for it; constrains the ensemble to the few maps consistent with what is known |
| **Processes** that simulators do not represent | Deeper borewells capture recharge first; a committee controlling a tank is captured by a few households | Computes the biophysical outcome (water-table rise in a zone of influence), not who receives it | Joins simulated outcomes to distributional mechanisms from social science and CSO reports, with local facts from community input, to estimate effects on equity |
| **Questions** that are open-ended or run backwards | "Is groundwater getting stressed here, and why?" | Runs forward from causes; diagnosis means expensive and ill-posed inverse calibration \[15\] | Chooses the variables and indicators, compiles a diagnosis rule or an index, and traces symptoms back to candidate causes |

### The graph as a quantization of process knowledge

A process model defines a response surface: an outcome as a function of drivers, parameters and context. An edge such as *cropping intensity ↑ → groundwater extraction ↑, where there is no canal* summarises that surface coarsely: the sign of a sensitivity, over a region of context space, sometimes with a threshold, a lag or a magnitude band. The graph is a piecewise-qualitative summary of those sensitivities, and a system archetype is a region of context space where the qualitative structure stays the same.

This is not a compromise peculiar to knowledge graphs. Land-surface models collapse thousands of species into a dozen plant functional types \[18\]; hydrology classifies catchments by functional similarity \[19\]; sustainability science names recurring social-ecological archetypes \[20\]. SEFT's functional types follow the same logic. What is new here is doing it at national scale, with every concept bound to computable CoRE Stack data, built partly by LLMs from literature with provenance, and revised continuously from community and CSO ground truth.

Two refinements matter for the research:

- **Not only simulators are quantized.** Many social mechanisms (borewell competition, elite capture, crop choice responding to prices) have no process model. Their edges summarise empirical studies and community knowledge. The graph is the one place where simulated, observational and lived evidence become comparable, which is why every edge records the method family of its evidence.
- **Quantize only as finely as decisions need.** An archetype is split only when the parts would get a different diagnosis or intervention. That gives ground-truth intake a stopping rule and protects small label sets from overfitting.

### Where the graph sits among alternatives

| Approach | Strong at | Weak for this setting |
| --- | --- | --- |
| Process models (SWAT, MODFLOW, LISFLOOD, WRF) \[12–14\] | Forward magnitudes; conservation laws | Calibration per site; equifinality \[15\]; little social behaviour; forward only |
| Learned emulators and hybrids \[16, 17\] | Scale; accuracy within the training range | Extrapolation under interventions; confounding; opacity |
| Panel causal inference (difference-in-differences, double ML) | Real effects, including social response | Needs treated units; one intervention and context at a time |
| Participatory qualitative models (fuzzy cognitive maps, Bayesian networks, system dynamics) \[27, 28, 29\] | Co-construction; contestable; social processes | Hand-built per site; not tied to data at scale; rarely revised |
| Qualitative reasoning and loop analysis \[22–26\] | Sign of response to sustained change; feedback; honest ambiguity | Ambiguity grows without magnitudes; hand-built |
| Direct LLM answers | Breadth, fluency | Invented variables, irreproducible, costly at scale \[3\] |
| The grounded knowledge graph | Cheap inverse diagnosis at 250,000-MWS scale; sign-level what-if across hydrology, ecology and livelihoods; traceable and contestable | No conservation laws; coarse magnitudes; sign ambiguity in loops; regionally wrong edges unless tested against data |

The graph's closest relatives are qualitative and archetype models, not simulators. It should orchestrate simulators rather than compete with them: decide which engine answers a question, choose the scenarios worth simulating, and take simulation results back as evidence.

## The framework

One base graph is fed by every source of knowledge and serves every downstream use; two loops let the uses correct it. The drawing below shows the whole system; the rest of the document refers back to its parts.

*[Diagram: Framework · seven sources, one base graph, six uses, two feedback loops. See the PDF in this folder.]*

**Sources.** Papers and reports are read by extraction pipelines (WaterKG \[4\], the land–atmosphere RAG \[5\]); LLM knowledge seeds a first graph (SEFT \[2\]); trait and interaction databases supply ecological dependencies (the avian graph \[6\]); CSO case studies supply mechanisms and labelled places \[7\]; community statements and answers arrive through Commons Connect and structured consultations \[63\]; CoRE Stack data tests edges statistically; and simulation results come back as evidence.

**The base graph** holds only types of relationships: concepts, edges, contexts, archetypes, context effects, loops and evidence, each concept bound to CoRE Stack entity types \[8\]. **Instance records** hold everything about named entities and time periods (labels, answers, statements, observations, assertions) and point to the graph by id.

**Uses.** Diagnosis rules and signals (SEFT, CoRE Insights) are compiled from the graph; what-if questions are answered by propagating along it; code for CoRE Lens \[9\] is written from the relevant subgraph; unseen variables are inferred from observed ones (as birds point to trees in the avian graph); explanations for stewards are generated from derivations; and simulation specifications decide what a simulator should run.

**Loops.** Ground-truth intake compares rule assertions with labels and revises either the graph or the rules. Simulation results return as process-simulation evidence, tagged with the simulator's model family so that one model's assumptions are not counted as independent support.

## The schema in brief

The full specification is in the companion schema document (v0.1); this section shows its shape and gives one real example of each element, taken from the SEFT-derived graph at SEFT commit a77407d \[2\]. The drawing shows how the elements refer to one another.

*[Diagram: Schema · six graph elements, with instance records and derived artefacts outside. See the PDF in this folder.]*

**Concepts** are variables of the landscape, each bound to a CoRE Stack entity type and given a kind: stock, flow, ratio, event, static context or condition. A concept is not an indicator; it is *observed by* one or more indicators through observation edges.

```json
{"id": "groundwater_storage", "entity_type": "mws", "kind": "stock",
 "label": "Groundwater storage",
 "seft": {"node": "S_gw", "role": "state"}, "review_state": "raw"}
```

**Conditions** are boolean concepts (holds, does not hold, unknown). Rule outputs in SEFT become conditions, so a diagnosis rule asserts a condition rather than adding a node of its own.

```json
{"id": "drought.kharif_drought", "entity_type": "mws", "kind": "condition",
 "polarity": "stress", "label": "Recurrent kharif drought",
 "asserted_by": "drought.kharif_drought"}
```

**Mechanism and structural edges** carry a sign, a relation string read from the kinds of their ends, the context in which they apply, any context effects, the spatial relation between the two entities and their evidence. A factor that changes how strongly an edge acts, but does not itself cause the response, is recorded as a context effect rather than as an edge. Here aquifer type, which SEFT drew as a cause of groundwater state, becomes a context effect on the storage-to-depth edge:

```json
{"id": "e089", "from": "groundwater_storage", "to": "groundwater_depth",
 "kind": "definitional", "sign": "-", "relation": "increase_leads_to_decrease",
 "applies_in": null, "spatial": "same_entity",
 "context_effects": [{"context": "ctx.aquifer == 'hard_rock'",
   "variables": ["aquifer_type"], "effect": "amplifies",
   "note": "Low specific yield turns each mm of storage lost into a large fall in level."}],
 "lag": null, "magnitude": null, "evidence": [], "review_state": "raw"}
```

**Observation edges** link a concept to an indicator in the shared registry and record the scale mismatch and known biases of the indicator:

```json
{"id": "o033", "from": "groundwater_storage", "to": "dg_share",
 "kind": "observation", "sign": "+", "scale": "native",
 "note": "Mean yearly delta G over mean yearly rainfall. Modelled storage change is biased negative; pooled percentiles only."}
```

**Evidence** entries carry a source, a method family (field experiment, panel statistics, process simulation, community statement, LLM prior and so on), a stance and a review state. Method families make independence explicit: two runs of one simulator are one family, not two confirmations. Confidence is computed from evidence by a configurable function whose weights are tuned on ground truth.

**Loops** name feedback cycles through a stock; their polarity is the product of the signs along them. None are filled in yet; the form is:

```json
{"id": "loop_pumping_depletion", "kind": "balancing",
 "stock": "groundwater_storage",
 "edges": ["<storage -> depth>", "<depth -> pumping cost>", "<pumping cost -> extraction>", "<extraction -> storage>"],
 "timescale": "years", "note": "Illustrative form only."}
```

**Instance records** sit outside the graph. A community statement about a named micro-watershed points to the type-level edge it bears on, so that many such statements, read together with each place's aquifer type, can decide where the edge holds:

```json
{"id": "stm_0001", "record_type": "community_statement",
 "entity": {"type": "mws", "id": "12_313424"},
 "related_entity": {"type": "forest_stand", "relation": "uphill"},
 "kg_refs": {"edges": ["e027"]},
 "value": {"claim": "e027", "sign": "+"},
 "text": "The forest on the hill keeps our wells full.",
 "review_state": "raw"}
```

(The record above is a format example with an invented statement.) **Derived artefacts** — signals, rules, indices, scenarios and simulation specifications — each keep a derivation listing the concepts, edges and contexts they were built from. When ground truth disagrees with a rule, the derivation shows whether the smallest fix lies in the artefact or in the graph.

## The research landscape

Seven traditions bear on this work. Each has concentrated on some stages of a knowledge graph's life — specifying what it may contain, constructing it, using it and revising it — and left others thin. The drawing lays them out by stage and places the problems of this document underneath.

*[Diagram: Research landscape · seven traditions by four stages, with four research areas and nine helper problems placed. See the PDF in this folder.]*

**Process models** (SWAT, LISFLOOD, WRF \[12–14\]) carry the most complete account of how water and energy move, and hybrid machine learning has made them faster and better at prediction \[16, 17\]. Their weaknesses for our purpose are known: many parameter sets fit the data equally well \[15\], they need inputs that are rarely observed at micro-watershed scale, and social processes sit outside them.

**Qualitative reasoning and loop analysis** \[22–26\] showed decades ago that signed graphs of stocks and flows support useful prediction without numbers, and participatory fuzzy cognitive maps \[27, 28\] showed that stakeholders can build such graphs. Neither tradition has a way to test or revise a graph against observed outcomes at scale.

**Socio-ecological frameworks** supply the vocabulary of contexts: Ostrom's framework \[10\], archetype analysis \[20\], state-and-transition models \[21\], catchment classification \[19\] and socio-hydrology \[11\]. They tell us what contexts matter but not how to bind them to data.

**Causal inference** \[30–33\] provides the semantics of intervention and tools to discover and test edges from data, including invariance across environments \[32\], which matches our idea that an edge holds in some contexts and not others.

**LLMs and KG construction** is the most active tradition: LLMs propose causal graphs \[34–39\], general extractors build graphs from text \[40\], domain graphs are built for water and earth science \[43, 44\], and retrieval over graphs answers questions \[41, 42\]. Recent audits show that LLM-built causal maps reflect the extraction procedure as much as the science \[38, 39\].

**Theory revision and distillation** \[47–49, 54, 55\] showed how a symbolic theory can be corrected by labelled examples and how a large model's knowledge can be distilled into a smaller, inspectable one. They have not been applied to landscape knowledge.

**Geospatial agents** \[57–59\] write GIS code from natural-language requests but do not draw on a domain graph to decide what to compute.

The gap common to all of them is the closing of the loop: a graph that is used for diagnosis and simulation, checked against ground truth and community knowledge, and revised in a way that can be audited. That is where the problems below sit.

## Research areas

Four problems, each large enough for a thesis or for two or three chapters of one. They share the schema, the SEFT-derived graph and the ground-truth labels, so results in one feed the others.

### A. One grounded graph from many sources

**Problem.** Build and maintain a single graph, in the canonical schema, from sources that disagree in vocabulary, granularity and reliability: an LLM-authored graph (SEFT \[2\]), relations extracted from papers and reports \[4, 5\], CSO case studies \[7\], trait databases \[6\], community statements and CoRE Stack data. Every element must stay grounded — in evidence, in data and in context — and conflicting claims must be reconciled, not overwritten.

*[Diagram: Problem A · claims are aligned, compared and, when they conflict, separated by a context and tested. See the PDF in this folder.]*

**Why it is hard.** Extractors return claims in the words of each paper; the same process appears as "recharge", "aquifer replenishment" or "rise in water table", which are a flow, a flow and a change in a ratio. LLM-built causal maps are known to vary with the extraction procedure \[38, 39\]. Above all, many disagreements are not errors: tree cover raises recharge on some soils and lowers it under thirsty plantations, so the right response to a conflict is often a context, not a vote.

**Research questions.**

- *A1 Alignment.* How should extracted claims be mapped to canonical concepts of the right kind and entity type, and how can the mapping report its own uncertainty?
- *A2 Reconciliation by context.* When claims about one edge disagree, when is the disagreement explained by a context variable already in the registry (aquifer, rainfall zone, archetype), and when does it call for a new one?
- *A3 Testing edges on data.* Which edges can be tested on the CoRE Stack panel through their observation edges, using invariance across contexts \[32\] and causal discovery on time series \[33\], and what does a test say when indicators are biased or at the wrong scale?
- *A4 Evidence and independence.* How should evidence from different method families be combined so that one simulator run twice, or one review cited by many papers, is not counted as several confirmations?
- *A5 Imprecision.* How should vague or hedged claims ("often", "in some areas") be represented and propagated?

**Evaluation.** Agreement with a held-out set of expert-reviewed edges; recovery of the mechanisms in CSO case studies; stability of the graph across extraction runs and prompts; fraction of edges with data bindings and tests.

**Key references.** \[2, 4–7, 32–40, 43, 44, 50–53\].

### B. Compiling the graph to diagnosis rules and revising it from ground truth

**Problem.** SEFT's diagnosis rules are, in effect, compiled from paths in its graph with thresholds on indicators. Treat this compilation explicitly: every rule keeps a derivation from the graph. When ground-truth labels or community answers disagree with a rule's assertion, find the smallest revision that explains the labels — and decide whether it belongs in the rule or in the graph.

*[Diagram: Problem B · compile, assert, compare, blame, revise; ask for labels where revisions compete. See the PDF in this folder.]*

**Why it is hard.** Labels are few, noisy and often given at the level of a pathway rather than a condition (SEFT's ground truth is of this kind). A disagreement can be blamed on a threshold, an indicator, an edge's sign, a missing context or an archetype that lumps unlike places together. Fitting the labels is easy; fitting them with a revision a hydrologist would accept, and that holds on other states, is the problem. This is the classic theory-revision setting \[54, 55\], now with an LLM able to propose revisions and data able to test them.

**Research questions.**

- *B1 Compilation.* Which paths and thresholds should become rules, and how should a derivation be recorded so that an assertion can be traced to the edges and contexts behind it?
- *B2 Blame.* Given a set of disagreements, which elements of the derivations are most likely at fault?
- *B3 Revision operators.* Change a threshold, add a context to an edge, add a context variable, split an archetype, add a concept: what criterion (description length, decision relevance, cross-state stability) chooses among them?
- *B4 Asking for ground truth.* Which places and which questions should agentic intake ask about next to separate competing revisions?
- *B5 Noisy and coarse labels.* How should pathway-level and community labels, with their likelihood ratios, enter the revision?

**Evaluation.** Accuracy on held-out ground truth, especially in states not used for revision; number and size of revisions; expert acceptance of revisions; comparison with SEFT's current rules and with a classifier trained on the same indicators.

**Key references.** \[2, 3, 45, 47–49, 54–56\].

### C. What-if analysis and simulation orchestration

**Problem.** Treat the graph as a quantization of what process models know: signs, rough magnitudes and lags of responses, over regions of context. Answer what-if questions by propagation on the graph where it is determinate; where it is not, decide which simulator to run, where and under which scenarios, and bring the results back as evidence that may split an edge's context or fix its sign.

*[Diagram: Problem C · propagate first; simulate only where the answer is ambiguous; return results as evidence. See the PDF in this folder.]*

**Why it is hard.** Qualitative propagation is ambiguous wherever opposing paths meet \[22–25\]; simulators are expensive, need inputs that are rarely observed at micro-watershed scale \[12–14\] and are themselves uncertain \[15\]; and social processes — who pumps, who migrates, who loses forest income — sit outside them. The graph must know where it is ignorant.

**Research questions.**

- *C1 Semantics.* What does a what-if answer mean on a signed, lagged, context-dependent graph, and how should ambiguity be reported?
- *C2 Value of a simulation.* Which runs most reduce the ambiguity of answers that matter for decisions (a check dam, a crop shift, a plantation)?
- *C3 Abstraction.* How should edge signs, magnitudes and context boundaries be derived from simulation ensembles and global sensitivity analysis \[60\]?
- *C4 Outside the simulator.* How should social and distributional edges be combined with simulated biophysical responses?
- *C5 Conflict.* What happens when a simulator contradicts literature or community knowledge?

**Evaluation.** Agreement of graph-propagated answers with held-out simulation runs; runs saved compared with grid sampling; comparison with emulators \[16, 17\] on accuracy and on explanation.

**Key references.** \[11–19, 22–25, 29, 60\].

### D. Inference under partial observation and across ecological levels

**Problem.** Many concepts that matter — soil moisture in the root zone, forest-dependent livelihoods, habitat quality — are not observed at micro-watershed scale. Use the graph abductively: infer unobserved concepts from observed indicators, from community answers and from indicator species, as the avian graph uses birds to point to trees and habitats \[6\]. Extend the graph across ecological levels, with habitats defined like archetypes.

**Why it is hard.** Abduction over a cyclic, context-dependent graph has many explanations for one pattern; observations are biased and at mismatched scales; and species–habitat links come from trait databases built for other regions.

**Research questions.**

- *D1 Abduction.* Which sets of hidden conditions best explain observed signals, and with what confidence?
- *D2 Questions.* Which community question most reduces uncertainty about a hidden concept, using SEFT's likelihood ratios?
- *D3 Levels.* How should species traits, habitat definitions and landscape concepts be linked?
- *D4 Calibration.* Are inferred probabilities calibrated against ground truth?

**Evaluation.** Recovery of indicators hidden on purpose; agreement with field surveys and bird records; information gain per community question.

**Key references.** \[6, 22, 23, 30, 31\].

## Helper problems

Each helper problem is a well-bounded piece that a student can finish in a year, uses the shared graph and data, and feeds one of the research areas. The first two are described more fully because they are the most immediately useful.

### H1. KG-guided code generation for CoRE Lens

**Problem.** Stewards and analysts ask questions such as "which micro-watersheds in this block are losing groundwater faster than rainfall can explain?" Answering needs code against CoRE Stack layers through CoRE Lens \[9\]. General GIS agents write such code from the question alone \[57–59\]; here the graph decides what to compute. The relevant subgraph names the concepts, the indicators that observe them, the entity types, the contexts that change the answer and the expected signs, so the generated code is both better targeted and checkable.

*[Diagram: H1 · question to answer through a subgraph, with checks drawn from the graph. See the PDF in this folder.]*

**Deliverable.** An agent that retrieves the subgraph, writes a plan, generates CoRE Lens code, runs it and checks the result against the graph's expectations (signs, ranges, known indicator biases such as the negative bias of modelled storage change).

**Evaluation.** A set of 50–100 questions with reference answers written by the team; accuracy, rate of runnable code and rate of caught errors, against the same agent without the graph and against published GIS agents \[57–59\]. *Feeds* A (which concepts lack indicators) and C (questions the graph cannot answer).

### H2. Agentic ground-truth intake

**Problem.** Ground truth arrives as field sheets, Commons Connect answers, CSO reports, photographs with notes and spreadsheets in many formats. An agent should turn each into instance records: resolve the place to a CoRE Stack entity id, fix the period, link the content to graph conditions or edges, attach source and reliability, and ask back when the place or the claim is ambiguous.

*[Diagram: H2 · intake from raw material to instance records, asking back when ambiguous. See the PDF in this folder.]*

**Deliverable.** The intake agent and a reviewed corpus of records in the instance format (record types label, community answer, community statement, observation).

**Evaluation.** Precision and recall of entity linking, period extraction and graph links against hand-built records; reviewer time per record; fraction of records usable by problem B. *Feeds* B and D.

### H3. Incremental literature ingestion

A new paper or report is extracted, aligned to concepts and compared with the graph; the output is a list of proposed changes (new evidence, a conflicting claim, a candidate context, a new concept) for review, never a silent edit. Builds on WaterKG and the land–atmosphere RAG \[4, 5\] and on general extractors \[40\]. *Evaluation:* recall of edges from held-out papers against expert extraction; stability across runs \[39\]; reviewer time. *Feeds* A.

### H4. Testing edges on the CoRE Stack panel

For every edge whose two ends both have observation edges, test its sign on the multi-year micro-watershed panel, overall and within each context (aquifer, rainfall zone, archetype), with tests of invariance \[32\] and lagged dependence \[33\]. Report where the data support, contradict or cannot speak to the edge. *Evaluation:* agreement with expert judgement; simulated recovery of known edges. *Feeds* A and B.

### H5. An evaluation benchmark for landscape knowledge graphs

Assemble a benchmark of edges with expert labels, what-if questions with reference answers and diagnosis tasks with ground truth, and use it to compare the SEFT-derived graph, a literature-extracted graph (WaterKG \[4\]) and an LLM asked directly \[34, 35\]. A shared benchmark is missing from the domain-KG literature \[43, 44\]. *Feeds* all four research areas.

### H6. Simulator input pipelines

Build reproducible pipelines that prepare SWAT \[12\] and LISFLOOD \[13\] inputs for a sample of micro-watersheds from CoRE Stack layers (land use, soils, terrain, rainfall), run baseline and intervention scenarios, and summarise responses in the form the graph can ingest. *Evaluation:* agreement of baseline runs with observed water balance; time per new watershed. *Feeds* C.

### H7. Distilling the graph into small local models

Distil the graph and its derivations into a small model that can answer what-if and diagnosis questions, or extract claims, on a laptop or phone without a network, following symbolic distillation \[47, 48\]. *Evaluation:* accuracy relative to the large model with the graph; size and speed. *Feeds* A and H8.

### H8. Explanations for stewards

Generate explanations of a diagnosis or a what-if answer from its derivation, in plain language and in Hindi or another local language, and test with stewards whether they understand, trust and can challenge them. *Evaluation:* a user study with CoRE Stack stewards; rate of useful challenges returned as community statements. *Feeds* B (challenges become labels).

### H9. Linking the avian graph and defining habitats

Define habitats in the same way as archetypes — as fixed contexts over landscape concepts — and link the avian graph's species and traits to them \[6\], so that bird records become evidence about habitat condition. *Evaluation:* agreement of habitat assignments with field records; baselines of species-distribution lookups without the graph. *Feeds* D.

## Shared infrastructure, evaluation and baselines

### What already exists

| Asset | State | Used by |
| --- | --- | --- |
| Schema v0.1 (companion document) | Complete draft with decisions and open questions | All |
| SEFT-derived graph (`kg/`, from SEFT commit a77407d) | 75 concepts, 94 edges and 63 observation edges for micro-watersheds; 3 concepts and 4 edges for waterbodies; 171 indicators; 9 node splits and 8 re-signed edges recorded in a changelog | All |
| Transformation script | Reproduces the graph from SEFT without changing SEFT; validates edge kinds | A, B |
| Ground-truth labels | 145 SEFT labels converted to instance records; most are pathway-level and lack a period | B, D, H2 |
| Derived rules and signals (kg/derived/) | SEFT's 28 MWS and 11 waterbody rules and 133 signals re-expressed as derived artefacts, each with a derivation into the graph, a sign check and a gap list; 5 MWS rules fully grounded, 15 partly, 8 not; waterbody rules await condition concepts | B, H1, H4 |
| Instance-record format | Labels, community answers, statements and observations, with illustrative examples | H2, B, D |
| Graph browser | Filters by edge and concept kind, separate tabs for micro-watersheds and waterbodies, JSON browser, changelog | All |
| CoRE Stack panel and CoRE Lens \[1, 9, 61, 62\] | Multi-year micro-watershed layers and query library | A, C, H1, H4, H6 |

### Evaluation principles

- **Hold out by place.** Split ground truth by state or district, not at random, so that a revision is judged on places it was not fitted to.
- **Report coverage.** For every result, report the fraction of concepts with indicators, edges with tests and labels with periods; a high score on a small covered part is not a high score.
- **Count revisions.** In B, report how many and what kind of changes were made to reach an accuracy, not only the accuracy.
- **Separate method families.** When reporting support for an edge, report it by method family so that agreement between a simulator and a paper built on that simulator is not mistaken for independent confirmation.
- **Keep the instance data honest.** Illustrative records stay marked as such and are never used for evaluation.

### Baselines

| Baseline | What it tests | Problems |
| --- | --- | --- |
| SEFT's current rules and graph \[2\] | Whether revision improves on the starting point | B, D |
| A classifier on the same indicators, no graph | Whether the graph adds anything beyond the data | B, D |
| An LLM asked directly, no graph \[34, 35\] | Whether the graph adds anything beyond the model | A, C, H1, H5 |
| A literature-extracted graph (WaterKG \[4\]) | Literature alone against reconciled sources | A, H5 |
| A GIS agent without the graph \[57–59\] | The value of the graph for code generation | H1 |
| Grid sampling of simulator runs; emulators \[16, 17\] | The value of graph-directed simulation | C, H6 |
| Random signs; a graph with edges shuffled | Floors that any result must clear | All |

## Suggested breakdown

The four research areas can be shared between two theses — one on building and revising the graph (A and B), one on using it for what-if analysis, simulation and inference (C and D) — or combined in one thesis that takes A, B and one of C or D.&#32;

*[Diagram: Suggested roadmap · two thesis lanes and a helper-problem lane over three years. See the PDF in this folder.]*

| Thesis | Chapter | Content | Depends on |
| --- | --- | --- | --- |
| Thesis 1: building and revising | 1 | Schema, SEFT-derived graph, evidence and independence (A1, A4, A5) | — |
|  | 2 | Reconciliation by context; testing edges on the panel (A2, A3) | H4, H5 |
|  | 3 | Compiling rules with derivations; revision from ground truth (B1–B3) | H2 |
|  | 4 | Active ground-truth acquisition; noisy labels (B4, B5) | H2, H8 |
| Thesis 2: using and simulating | 1 | Semantics of what-if on the graph (C1) | — |
|  | 2 | Value of simulation; abstraction of simulation ensembles (C2, C3) | H6 |
|  | 3 | Social edges and conflicts with simulators (C4, C5) | A |
|  | 4 | Abduction, question selection and habitats (D1–D4) | H9 |

A single thesis could take Thesis 1 chapters 1–3 and Thesis 2 chapter 2, which together close both loops in the framework.

## References

ACM reference format, numbered in order of the list; items \[2\]–\[9\] are project materials of the CoRE Stack collaboration.

- &#91;1\] CoRE Stack. 2025. *CoRE Stack: Commoning Technologies for Resilience and Equality.* Collaborative for Future-Proofing (CFPT) and ACT4D Lab, IIT Delhi. https://core-stack.org
- &#91;2\] ACT4D Lab, IIT Delhi. 2026. *SEFT knowledge graph, diagnosis rules and waterbody atlas.* GitHub repository, branch waterbody-atlas, commit a77407d. Dashboard: https://act4d.iitd.ac.in/seft/web/index.html
- &#91;3\] ACT4D Lab, IIT Delhi. 2026. *CoRE Insights: landscape problem diagnosis.* Blog, dashboard and GitHub repository landscape-problem-diagnosis.
- &#91;4\] Saksham Kumar. 2026. *WaterKG.* M.Tech. project report, IIT Delhi.
- &#91;5\] ICTD Group, IIT Delhi. 2026. *Retrieval-augmented reasoning about land–atmosphere interactions (Climate RAG).* Working draft.
- &#91;6\] Yuvika, Mannat and Rajasree. 2026. *Avian-KG: an avian knowledge graph for habitat inference.* Project documents, IIT Delhi.
- &#91;7\] ACT4D Lab, IIT Delhi. 2026. *Natural resource management by civil-society organisations: case studies and taxonomy.* Working draft.
- &#91;8\] ACT4D Lab, IIT Delhi. 2026. *Spatial Entity Model (SEM) for the CoRE Stack.* Working draft.
- &#91;9\] Apoorva Kashyap. 2026. *core-lens.* GitHub repository. https://github.com/ApoorvaKashyap/core-lens
- &#91;10\] Elinor Ostrom. 2009. A general framework for analyzing sustainability of social-ecological systems. *Science* 325, 5939, 419–422.
- &#91;11\] Murugesu Sivapalan, Hubert H. G. Savenije and Günter Blöschl. 2012. Socio-hydrology: A new science of people and water. *Hydrological Processes* 26, 8, 1270–1276.
- &#91;12\] Jeffrey G. Arnold, Raghavan Srinivasan, Ranjan S. Muttiah and Jimmy R. Williams. 1998. Large area hydrologic modeling and assessment Part I: Model development. *Journal of the American Water Resources Association* 34, 1, 73–89.
- &#91;13\] Johannes M. van der Knijff, Jalal Younis and Ad P. J. De Roo. 2010. LISFLOOD: A GIS-based distributed model for river basin scale water balance and flood simulation. *International Journal of Geographical Information Science* 24, 2, 189–212.
- &#91;14\] William C. Skamarock, Joseph B. Klemp, Jimy Dudhia, David O. Gill, Zhiquan Liu, Judith Berner, Wei Wang, Jordan G. Powers, Michael G. Duda, Dale M. Barker and Xiang-Yu Huang. 2019. *A Description of the Advanced Research WRF Model Version 4.* Technical Note NCAR/TN-556+STR. National Center for Atmospheric Research.
- &#91;15\] Keith Beven. 2006. A manifesto for the equifinality thesis. *Journal of Hydrology* 320, 1–2, 18–36.
- &#91;16\] Frederik Kratzert, Daniel Klotz, Guy Shalev, Günter Klambauer, Sepp Hochreiter and Grey Nearing. 2019. Towards learning universal, regional, and local hydrological behaviors via machine learning applied to large-sample datasets. *Hydrology and Earth System Sciences* 23, 12, 5089–5110.
- &#91;17\] Chaopeng Shen, Alison P. Appling, Pierre Gentine et al. 2023. Differentiable modelling to unify machine learning and physical models for geosciences. *Nature Reviews Earth & Environment* 4, 552–567.
- &#91;18\] Gordon B. Bonan, Samuel Levis, Laurent Kergoat and Keith W. Oleson. 2002. Landscapes as patches of plant functional types: An integrating concept for climate and ecosystem models. *Global Biogeochemical Cycles* 16, 2.
- &#91;19\] Thorsten Wagener, Murugesu Sivapalan, Peter Troch and Ross Woods. 2007. Catchment classification and hydrologic similarity. *Geography Compass* 1, 4, 901–931.
- &#91;20\] Christoph Oberlack, Diana Sietz, Elisabeth Bürgi Bonanomi et al. 2019. Archetype analysis in sustainability research: Meanings, motivations, and evidence-based policy making. *Ecology and Society* 24, 2, Article 26.
- &#91;21\] Brandon T. Bestelmeyer, Joel R. Brown, Kris M. Havstad, Robert Alexander, George Chavez and Jeffrey E. Herrick. 2003. Development and use of state-and-transition models for rangelands. *Journal of Range Management* 56, 2, 114–126.
- &#91;22\] Richard Levins. 1974. Discussion paper: The qualitative analysis of partially specified systems. *Annals of the New York Academy of Sciences* 231, 1, 123–138.
- &#91;23\] Jeffrey M. Dambacher, Hiram W. Li and Philippe A. Rossignol. 2002. Relevance of community structure in assessing indeterminacy of ecological predictions. *Ecology* 83, 5, 1372–1385.
- &#91;24\] Kenneth D. Forbus. 1984. Qualitative process theory. *Artificial Intelligence* 24, 1–3, 85–168.
- &#91;25\] Benjamin Kuipers. 1986. Qualitative simulation. *Artificial Intelligence* 29, 3, 289–338.
- &#91;26\] Bert Bredeweg, Floris Linnebank, Anders Bouwer and Jochem Liem. 2009. Garp3: Workbench for qualitative modelling and simulation. *Ecological Informatics* 4, 5–6, 263–281.
- &#91;27\] Steven A. Gray, Erin Gray, Michael Cox and Stefan Henly-Shepard. 2013. Mental Modeler: A fuzzy-logic cognitive mapping modeling tool for adaptive environmental management. In *Proceedings of the 46th Hawaii International Conference on System Sciences (HICSS)*. IEEE, 965–973.
- &#91;28\] Alexey Voinov and François Bousquet. 2010. Modelling with stakeholders. *Environmental Modelling & Software* 25, 11, 1268–1281.
- &#91;29\] John D. Sterman. 2000. *Business Dynamics: Systems Thinking and Modeling for a Complex World.* McGraw-Hill, Boston.
- &#91;30\] Judea Pearl. 2009. *Causality: Models, Reasoning, and Inference* (2nd ed.). Cambridge University Press.
- &#91;31\] Craig Boutilier, Nir Friedman, Moisés Goldszmidt and Daphne Koller. 1996. Context-specific independence in Bayesian networks. In *Proceedings of the 12th Conference on Uncertainty in Artificial Intelligence (UAI)*. 115–123.
- &#91;32\] Jonas Peters, Peter Bühlmann and Nicolai Meinshausen. 2016. Causal inference by using invariant prediction: Identification and confidence intervals. *Journal of the Royal Statistical Society Series B* 78, 5, 947–1012.
- &#91;33\] Biwei Huang, Kun Zhang, Jiji Zhang, Joseph Ramsey, Ruben Sanchez-Romero, Clark Glymour and Bernhard Schölkopf. 2020. Causal discovery from heterogeneous/nonstationary data. *Journal of Machine Learning Research* 21, 89, 1–53.
- &#91;34\] Emre Kıcıman, Robert Ness, Amit Sharma and Chenhao Tan. 2024. Causal reasoning and large language models: Opening a new frontier for causality. *Transactions on Machine Learning Research.*
- &#91;35\] Masayuki Takayama, Tadahisa Okuda, Thong Pham, Tatsuyoshi Ikenoue, Shingo Fukuma, Shohei Shimizu and Akiyoshi Sannai. 2024. Integrating large language models in causal discovery: A statistical causal approach. arXiv:2402.01454.
- &#91;36\] Taiyu Ban, Lyuzhou Chen, Derui Lyu, Xiangyu Wang, Qinrui Zhu and Huanhuan Chen. 2025. Integrating large language model for improved causal discovery. *IEEE Transactions on Artificial Intelligence.* https://doi.org/10.1109/TAI.2025.3560927
- &#91;37\] Samarth KaPatel, Sofia Nikiforova, Giacinto Paolo Saggese and Paul Smith. 2026. DMCD: Semantic-statistical framework for causal discovery. arXiv:2602.20333.
- &#91;38\] Ryan Saklad, Aman Chadha, Oleg V. Pavlov and Raha Moraffah. 2026. Can large language models infer causal relationships from real-world text? In *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*. 21957–21989.
- &#91;39\] Caleb Tan. 2026. Extraction is representation: Auditing LLM-generated causal maps of science. In *Advances in Neural Information Processing Systems (NeurIPS 2026).*
- &#91;40\] Belinda Mo et al. 2025. KGGen: Extracting knowledge graphs from plain text with language models. In *Advances in Neural Information Processing Systems (NeurIPS 2025).* arXiv:2502.09956.
- &#91;41\] Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt and Jonathan Larson. 2024. From local to global: A graph RAG approach to query-focused summarization. arXiv:2404.16130.
- &#91;42\] Patrick Lewis, Ethan Perez, Aleksandra Piktus et al. 2020. Retrieval-augmented generation for knowledge-intensive NLP tasks. In *Advances in Neural Information Processing Systems 33.* 9459–9474.
- &#91;43\] Xubo Han, Bing Liu, Zhengyu Yang and Wenzhe Tang. 2026. Study on the application of knowledge graph and large language model in question answering on water conservancy knowledge field. *Earth Science Informatics* 19, Article 88. https://doi.org/10.1007/s12145-026-02140-8
- &#91;44\] Yanhong Song, Ping Ai, Chuansheng Xiong, Jintao Li and Shicheng Gong. 2025. Research on construction and application of water processes based on knowledge graph: Analysis of dynamic paths and impact factors. *Water* 17, 13, Article 2020. https://doi.org/10.3390/w17132020
- &#91;45\] Yanbin Wei, Qiushi Huang, Yu Zhang and James T. Kwok. 2023. KICGPT: Large language model with knowledge in context for knowledge graph completion. In *Findings of the Association for Computational Linguistics: EMNLP 2023.* 8667–8683.
- &#91;46\] Antoine Bosselut, Hannah Rashkin, Maarten Sap, Chaitanya Malaviya, Asli Celikyilmaz and Yejin Choi. 2019. COMET: Commonsense transformers for automatic knowledge graph construction. In *Proceedings of the 57th Annual Meeting of the ACL.* 4762–4779.
- &#91;47\] Peter West, Chandra Bhagavatula, Jack Hessel et al. 2022. Symbolic knowledge distillation: From general language models to commonsense models. In *Proceedings of NAACL 2022.* 4602–4625.
- &#91;48\] Huanxuan Liao et al. 2025. SKIntern: Internalizing symbolic knowledge for distilling better CoT capabilities into small language models. In *Proceedings of COLING 2025.* 3203–3221.
- &#91;49\] Ruochen Wang, Si Si, Felix Yu, Dorothea Wiesmann, Cho-Jui Hsieh and Inderjit Dhillon. 2025. Large language models are interpretable learners. In *International Conference on Learning Representations (ICLR 2025).*
- &#91;50\] Phillip Schneider, Tim Schopf, Juraj Vladika, Mikhail Galkin, Elena Simperl and Florian Matthes. 2022. A decade of knowledge graphs in natural language processing: A survey. In *Proceedings of AACL-IJCNLP 2022.* 601–614.
- &#91;51\] Aidan Hogan, Eva Blomqvist, Michael Cochez et al. 2021. Knowledge graphs. *ACM Computing Surveys* 54, 4, Article 71.
- &#91;52\] Shirui Pan, Linhao Luo, Yufei Wang, Chen Chen, Jiapu Wang and Xindong Wu. 2024. Unifying large language models and knowledge graphs: A roadmap. *IEEE Transactions on Knowledge and Data Engineering* 36, 7, 3580–3599.
- &#91;53\] Mikhail Galkin, Priyansh Trivedi, Gaurav Maheshwari, Ricardo Usbeck and Jens Lehmann. 2020. Message passing for hyper-relational knowledge graphs. In *Proceedings of EMNLP 2020.* 7346–7359.
- &#91;54\] Dirk Ourston and Raymond J. Mooney. 1994. Theory refinement combining analytical and empirical methods. *Artificial Intelligence* 66, 2, 273–309.
- &#91;55\] Geoffrey G. Towell and Jude W. Shavlik. 1994. Knowledge-based artificial neural networks. *Artificial Intelligence* 70, 1–2, 119–165.
- &#91;56\] Xinkui Zhao, Haode Li, Yifan Zhang, Guanjie Cheng and Yueshen Xu. 2025. TRAIL: Joint inference and refinement of knowledge graphs with large language models. arXiv:2508.04474.
- &#91;57\] Jinzhen Han, JinByeong Lee, Yuri Shim, Jisung Kim and Jae-Joon Lee. 2026. GISclaw: An open-source LLM-powered agent system for full-stack geospatial analysis. arXiv:2603.26845.
- &#91;58\] Qianheng Zhang, Song Gao, Chen Wei, Yibo Zhao, Ying Nie, Ziru Chen, Shijie Chen, Yu Su and Huan Sun. 2025. GeoAnalystBench: A GeoAI benchmark for assessing large language models for spatial analysis workflow and code generation. arXiv:2509.05881.
- &#91;59\] Yuxing Chen, Weijie Wang, Sylvain Lobry and Camille Kurtz. 2024. An LLM agent for automatic geospatial data analysis. arXiv:2410.18792.
- &#91;60\] Andrea Saltelli, Marco Ratto, Terry Andres, Francesca Campolongo, Jessica Cariboni, Debora Gatelli, Michaela Saisana and Stefano Tarantola. 2008. *Global Sensitivity Analysis: The Primer.* John Wiley & Sons.
- &#91;61\] Chahat Bansal et al. 2021. IndiaSat: A pixel-level dataset for land-cover classification on three satellite systems — Landsat-7, Landsat-8, and Sentinel-2. In *Proceedings of the 4th ACM SIGCAS Conference on Computing and Sustainable Societies (COMPASS).* 147–155.
- &#91;62\] Dhruvi Goyal, Harsh Singh Chauhan and Aaditeshwar Seth. 2024. Scalable monitoring of tree canopy density and height in India at high spatial resolutions. In *Proceedings of the 13th International Conference on Information & Communication Technologies and Development (ICTD 2024).* ACM.
- &#91;63\] S. Chatterjee, A. Gupta, S. A. Mehta, A. Seth, P. Prasad and A. Tannirkulam. 2023. *Community Consultations on Natural Resource Management: A Social-Ecological Approach.* Technical report, IIT Delhi. https://www.cse.iitd.ac.in/\~aseth/community-consultations.pdf
