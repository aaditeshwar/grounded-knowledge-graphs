# Next steps: plan

Status: agreed directions, to be taken up later (December 2026). Nothing here has been built yet. Rule and KG changes listed here are proposals to discuss before they are made.

The KG is the shared base. LLM querying and code generation is one use of it; SEFT's rules and signals are another; what-if analysis, hidden-concept inference, explanations and simulation specifications are further uses. Each use owns its own downstream artefacts and reads the KG at a pinned version.

**SEFT–KG separation.** The KG owns the causal graphs (micro-watershed and waterbody): concepts, edges, signs, contexts and evidence. SEFT owns everything downstream that is calibrated against ground truth: variables, signals, thresholds, rules, questions, interventions and schemes. Knowledge-based changes are made in the KG. Ground-truth-based changes are made in SEFT. Each KG release comes with proposals for enhancing SEFT's rules and signals (step 2b).

| # | Step | Depends on | Size |
|---|---|---|---|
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

---

## 1. Domain review of both graphs and KG release 0.2

The first KG was derived from SEFT 0.3 (commit `a77407d`) with a structural review: splits, re-signs, re-routes and flow shortcuts, all in `grounded-kg/CHANGELOG.md`. The second review (December 2026) checks both graphs against domain knowledge. It looks for two things: corrections (what the graph says wrongly) and additions (blind spots: what it does not say). Each finding needs a decision before it is made.

### 1a. Micro-watershed graph: corrections

| Finding | Proposed change |
|---|---|
| Rainfall reaches soil moisture and tanks only through variability | Add rainfall → soil moisture (+) and rainfall → surface water storage (+) |
| Tank recharge exists only per waterbody (w003); KGLens does not follow the MWS ↔ waterbody links, so a question about MWS surface water never reaches groundwater | Let KGLens traverse `links.json`, or add the MWS-level edge surface water storage → groundwater recharge (+), stronger in hard rock |
| Nothing feeds canal seepage, so canal irrigation has no path to groundwater | Add canal inflow → canal seepage (+) |
| e010: wells fail only in hard rock | Make it unconditional, with hard rock as an amplifying context effect |
| e011: rabi area depends on groundwater even under canals | Gate it on no canal, or weaken it where a canal exists |
| o017: irr_share measures extraction whether or not a canal irrigates | Gate it on no canal |
| e030 runs the wrong way | Reverse it: farmland abandonment → commons vegetation (scrub) |
| e038 uses alluvial aquifer as a stand-in for floodplain | Use a terrain or floodplain context, or record it as a gap |
| e009 (ET lowers storage) double-counts extraction | Keep only rain-fed ET not met by pumping, or drop it |
| o031 uses the change in storage to observe storage itself | Mark it as observing the trend, so sign checks compare against the change |
| KGLens follows the structural edge rainfall → variability as a causal step | Skip structural edges in path searches |

### 1b. Micro-watershed graph: blind spots (additions to consider)

| Missing | Why it matters | Data hook |
|---|---|---|
| Crop choice (sugarcane, paddy, other water-intensive crops) → extraction | Cropping intensity alone misses the biggest driver of demand | Crop-type layers where CoRE Stack has them; else a community question |
| Energy access and power pricing → extraction | A main reason pumping continues after water levels fall | Context or community question |
| Irrigation return flow → recharge, especially under canals and paddy | Explains rising water tables in canal commands | Canal context, paddy share |
| Depth to water → pumping cost → extraction, and → deeper drilling | The feedback that turns decline into a race to the bottom | Hidden; community question on well depth |
| Soil texture and depth as a static context for recharge and soil moisture | Same rainfall, very different infiltration | Soil layers, if available |
| Rainfall intensity and extreme events (distinct from totals) → runoff, erosion, floods, tank inflow | Totals hide the events that do damage | Daily rainfall |
| Temperature and heat → ET and crop stress | Warming raises demand even at the same rainfall | Temperature layers |
| Irrigation efficiency (drip, sprinkler) as an intervention → extraction | A common scheme with a contested net effect (rebound) | Scheme records |
| Upstream → downstream flows between micro-watersheds | Check dams and diversions upstream change what arrives below | Drainage network (schema 0.2) |

### 1c. Waterbody graph: what exists

SEFT has no waterbody causal graph: its waterbody knowledge is 11 rules over 20 signals, with waterbody types (`types.json`) and water uses (`roles.json`). The KG's waterbody graph was added by the transform and is minimal:
- 3 concepts: waterbody storage (stock), siltation (flow) and cropping intensity in the zone of influence (ratio);
- 4 edges: siltation → storage (−), storage → zone-of-influence cropping (+), storage → MWS groundwater recharge (+), MWS groundwater storage → waterbody storage (+);
- 9 observation edges.

None of SEFT's 11 waterbody rules asserts a condition that is a KG concept, so all 11 are ungrounded.

### 1d. Waterbody graph: corrections and blind spots

| Finding | Proposed change |
|---|---|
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

### 1e. Is the waterbody graph DPSIR-style?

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

---

## 2. SEFT takes its causal graphs from the KG

### Ownership

| Element | Owner | Why |
|---|---|---|
| Concepts, kinds, mechanism and other edges, signs, contexts on edges, evidence | **KG** | Knowledge: changes come from literature, review, data tests and statements |
| Variables (indicator formulas), signals, thresholds, rules (`stresses`), intensities, archetypes, community questions and likelihood ratios, interventions, schemes, notes | **SEFT** | Calibrated against ground truth and used in the atlas |
| Derivation of each SEFT rule from the KG (grounding) | **KG repo**, run against SEFT's rules | It checks rules against knowledge |

The open question is indicators and contexts. Their formulas and thresholds are SEFT's, but KG observation edges and `applies_in` refer to them. Proposal: SEFT keeps the definitions, and the KG refers to them by id, with a pinned copy for KGLens. Revisit if a second consumer needs to change them.

### What is in SEFT's `causal_graph.json` today

- `nodes` (36) and `edges` (87): the graph. Read only by `seft/validate.py` and the atlas's graph view (`web/index.html`, the graph page and node pages).
- `stresses` (28 rules), `confidence_scale` and `evaluation` (the description of how rules are evaluated): read by:
  - the pipeline, rescoring and priority code (`seft/stresses.py`, `pipeline.py`, `rescore.py`, `priority.py`);
  - ground-truth checking and export (`groundtruth.py`, `export.py`);
  - core-seft (`core_seft/session.py`, `report_sections.py`);
  - `tools/groundtruth_whatif.py`;
  - the atlas.
- No other knowledge file refers to node ids. Each rule refers to its node through `stress.node`.

So the file splits cleanly into a graph part and a rules part.

### Refactoring steps in SEFT

1. **Split the file.**
   - `knowledge/rules.json` gets `stresses`, `confidence_scale` and `evaluation`, unchanged.
   - Each rule gains `concept`: the KG condition id, from `mapping.json`'s node targets.
   - `node` stays for one release, then goes.
2. **Vendor the graph.**
   - `knowledge/graph/` holds a pinned KG release: concepts, edges, waterbody concepts and edges, links, and the context and indicator references. The waterbody graph is new to SEFT: today `knowledge/waterbody/` has rules and signals but no graph.
   - It also holds a SEFT-shaped projection, `graph/seft_view.json`: nodes with DPSIR role and kind, and edges with kind, sign, contexts and mechanism, for the atlas.
   - `knowledge/manifest.json` records `kg_version`, the KG commit and a checksum.
3. **A pull tool.** `tools/pull_kg.py --version core-kg-0.2` copies a release into `knowledge/graph/`, checks the checksum and runs validation. It never edits the KG.
4. **Loaders.**
   - `load_graph()` becomes `load_rules()` in `seft/stresses.py` and its callers: pipeline, rescore, priority, ground truth, export, core-seft session and report sections, and the what-if tool.
   - For one release, `load_graph()` stays as a shim that returns `{nodes, edges}` from the projection together with `stresses` from `rules.json`, so nothing downstream breaks.
5. **Validation.** `seft/validate.py` checks that:
   - every rule's `concept` is a condition in the pinned KG;
   - every signal's variable is an indicator the KG observes, or is listed as unobserved;
   - the KG's derivations of SEFT's rules (grounding) load, with ungrounded rules reported as warnings, not errors.
6. **The atlas.**
   - The graph view draws the KG projection: kinds, DPSIR role as layout, contexts on edges, observation edges to indicators.
   - Node pages show mechanisms and evidence.
   - Rule pages show each rule's derivation and grounding status.
7. **Retire `seft/kg/`.** The transform and mapping move to the KG repository's history. SEFT keeps only the pull tool.
8. **Release.** Bump the knowledge pack to 0.6.0. core-seft's API is unchanged; its schema gains the KG version.

### Keeping the two in step

- **A KG release** lists the SEFT rules whose derivation it touches, with the grounding changes: a SEFT maintainer can see which rules to look at.
- **A SEFT rule change** (from ground truth): the KG repo re-runs grounding against the new rules. A rule that becomes ungrounded is a prompt to ask whether the KG lacks an edge.
- **A new SEFT node:** it no longer exists. A concept SEFT needs is requested from the KG.
- **Blame for a ground-truth disagreement** (research area B) uses the derivation: a threshold or signal is a SEFT change; an edge, sign or context is a KG change.

---

## 2b. SEFT rules and signals enhanced from the updated graphs

With the separation in place, an updated graph is a source of proposals for SEFT. It never changes SEFT directly: SEFT decides with ground truth.

**What a KG release proposes** (in `grounded-kg/review/seft-proposals-<version>.md`):
- **New signals:** a new observation edge (for example, crop-type share observing water-intensive cropping) suggests a signal on that indicator, with a direction taken from the edge's sign.
- **New or changed context gates:** a changed `applies_in` (e011 gated on no canal) suggests adding that context signal to the rules that rely on the edge.
- **New rules:** a condition concept with a clear derivation and no SEFT rule (for example, the waterbody conditions in 1d, or deeper drilling from depth and pumping cost) suggests a rule. The proposal gives its derivation; SEFT writes the trigger and the thresholds.
- **Rules to revisit:** a rule whose grounding status changed, or whose signal now disagrees in sign with the graph.
- **Community questions:** a hidden concept with no question suggests one (encroachment, crop failure).

**How SEFT takes them up:**
- A SEFT maintainer accepts, edits or rejects each proposal, and calibrates the accepted ones on ground truth (`config/groundtruth/`).
- The KG repo then re-runs grounding against the new rules.
- The waterbody rules are the first case: once 1d adds their conditions and flows, all 11 can be grounded, and their contexts (eroding catchment, canal tail, groundwater stress) become edges rather than ad hoc gates.

---

## 3. Schema 0.2 additions

Several capabilities need the same additions, so they are made once.

| Addition | Used by | What it is |
|---|---|---|
| Community observation edges | 4, 5 | Edge kind `community_observation`: concept → a SEFT community question option, with SEFT's likelihood ratio and the question id |
| Intervention concepts | 6, 7 | Kind `intervention`, from SEFT's `interventions.json`, with mechanism edges to the flows and stocks they change (check dam → recharge +, surface water storage +, downstream inflow −) |
| Cross-entity edges | 6, 7 | `spatial: upstream_to_downstream` along the drainage network, and MWS ↔ waterbody where they are not already linked |
| Edge strength and lag | 6 | `strength` (weak, moderate, strong) and `lag` (within a season, 1–3 years, longer), each with its source; null until known |
| Hidden-concept marker | 5 | Computed, not stored: a variable with no indicator. KGLens lists them with their evidence channels |
| Evidence method family | 1, 7 | Each evidence item says literature, review, data test, steward statement or process model, so one simulator run twice counts once |

Each addition gets a schema note in `docs/`, a validator check in the transform and KGLens support.

---

## 4. Steward observations in queries

**Principle.** The step that finds the focal concepts also finds what the user has told us, and passes it on. It is the same idea as core-seft's re-evaluation of rules from community answers, applied to the LLM loop. Observations come from the question itself where the model can find them. Where a hidden concept decides the answer and nothing was said about it, the loop asks, as SEFT asks its community questions.

**Changes to the loop**

1. **Planning.**
   - The planner's output gains `observations`: a list of `{text, concept, value or direction, place, period, certainty}`.
   - A new KGLens query, `bind_observation`, resolves each one:
     - to a KG concept;
     - where one exists, to a community question option (through the community observation edges), with its likelihood ratio;
     - to the indicator it would be compared with, if any.
2. **Asking.**
   - If the answer depends on a hidden concept that has a community question, and the user said nothing about it, routing adds a follow-up question, as it does now when a place is missing.
   - The answer is still given, together with what would change it.
3. **Declaration and code.**
   - The declaration gains an `observed` block.
   - The code receives observations as named constants (`OBS_well_failure = True`, place, period) and is expected to use them: stratify by them, compare them with the data, or weigh a rule with them.
   - The checker adds a warning when a declared observation is never used.
4. **Conditions.** For a condition with a community observation edge, the posterior is the rule's data-based prior times the likelihood ratio of each answer, as SEFT's `questions.json` assessment does. A small helper in KGLens makes this one call.
5. **Disagreement.**
   - When an observation disagrees with the data (the data says storage is stable but wells failed), the answer says so and names the likely reasons: indicator bias, a missing edge or the wrong context.
   - The run log gets a `kg_feedback` entry for review. There is no write-back.
6. **Answer and judge.**
   - The answer must say which observations it used.
   - The judge gains a criterion: "uses the user's observations correctly".
   - The no-KG run gets the same question text, so the comparison stays fair.

**Evaluation.** Add examples whose questions carry observations, taken from SEFT's community answer examples and ground-truth pathways. Measure:
- extraction precision and recall of observations;
- whether the answer changes in the right direction with and without the observation;
- how often the follow-up question is the most informative one.

**Story.** Simulators and the code loop both run well on data already in CoRE Stack. What they cannot see is what stewards know: well depth, failure, deeper drilling, crop failure, migration, debt. The KG says exactly which concepts are hidden, which observation would reveal each, and how much it is worth. That makes the steward's knowledge a first-class input rather than context.

---

## 5. Hidden concepts as a capability

A hidden concept is a variable with no indicator: today well failure, recharge, depth to water, crop yield and failure, migration, deeper drilling, canal seepage, tank siltation and encroachment. Inferring one is abduction over the graph.

**Evidence channels per hidden concept** (from the KG):
- measurable causes upstream;
- measurable symptoms downstream;
- rules that assert it or stand in for it;
- community questions that observe it (from step 3);
- later, indicator species and habitats (research area D3).

**New KGLens query.** `infer_hidden(concept, context)` returns the channels:
- each with the indicator or question;
- the expected sign;
- the path and its contexts;
- a likelihood ratio where one is known.

**Code generation.** For questions with the intent `hidden` and the kind `kg_and_data`, the code:
1. computes each data channel for the place;
2. combines the channels: prior from SEFT's base prior, likelihood ratios from SEFT's scale or estimated from ground truth, and treating channels on the same path as one, so a cause and its own effect are not counted twice;
3. reports likely, possible or unlikely with an interval, and the competing explanations;
4. names the next question that would most change the answer (research area D2).

**Calibration.** Against SEFT's ground-truth pathways (`config/groundtruth/`) and held-out community answers. Hide an observed indicator on purpose and check that it is recovered.

**Later.** Ranking competing explanations properly (abduction over sets of causes), and the avian graph for habitat concepts.

---

## 6. What-if as a capability

Built in levels, each useful on its own.

**Level 1: propagation (signs).**
- A KGLens query, `what_if(change, context, targets, hops)`:
  - `change` is a concept or intervention and a direction;
  - it returns each target's net effect, classified as determinate, ambiguous (opposing paths), unclear (an edge of unclear sign), gated off (an edge does not hold in this context) or out of reach;
  - it also returns the feedback loops on the way and their sign.
- The router marks the question's intent as `what_if` (section *Routing: kind and intent* below). Its kind stays `kg_only`, or becomes `kg_and_data` for level 3.
- The answer must state the ambiguity rather than resolve it by guessing.

**Level 2: interventions and space.** Intervention concepts and upstream-to-downstream edges from step 3, so "a check dam upstream" has a path to a downstream micro-watershed.

**Level 3: empirical analogues.** A code route that answers a what-if from data:
- find micro-watersheds that went through the change (cropping intensity rose, or a structure was built) and comparable ones that did not;
- match on the KG's confounders and the contexts where the edges hold;
- compare outcomes.

This needs only what exists now: KGLens gives what to match on, core-seft gives the panel. It is the bridge between signs and simulation.

**Level 4: magnitudes and lags.**
- Fill `strength` and `lag` from literature, from data tests on the panel by context (helper problem H4) and from simulations (step 7).
- Propagation then reports orders of magnitude and timing where they are known.

**Evaluation.** A what-if benchmark with reference answers (helper problem H5); agreement with empirical analogues; later, agreement with simulation runs.

---

## 7. `suggest_simulation` and a simulator registry

**When it runs.**
- As a stage after the answer, only when the answer is ambiguous in a way a simulator could resolve:
  - an edge of unclear sign on a decisive path;
  - opposing paths;
  - a what-if that needs magnitudes;
  - a hidden hydrological concept that decides the answer.
- Or when the user asks.

It does not run after every answer. The trigger comes from the propagation result (step 6) or from the run's cited edges.

**What it returns: a `SimulationSpec`.**
- The question it would settle, and the edges or concepts it targets.
- The simulator, and why that one.
- Variables: the inputs to perturb (scenario) and the outputs to read, each mapped to a KG concept, with units and how to aggregate from the model's units (HRU, sub-basin) to the micro-watershed.
- The scenario: baseline and change (land use, an intervention, a climate perturbation).
- Sampling: context strata (aquifer, canal, terrain), with candidate micro-watershed ids chosen by code from core-seft.
- The inputs needed, which CoRE Stack layers provide them, and which are missing.
- How the result returns: as evidence of method family "process model" on the named edges, possibly splitting a context.

**The registry.** A new file, `grounded-kg/simulators.json`, with one entry per simulator:
- **Simulators:** SWAT or SWAT+, VIC, MODFLOW, LISFLOOD, and a crop model such as APSIM or DSSAT.
- **Fields per simulator:**
  - scale and time step;
  - inputs and the CoRE Stack layers that can provide them;
  - outputs;
  - parameters tied to KG contexts (for SWAT, aquifer type informs the groundwater delay and baseflow recession parameters);
  - how interventions are represented (a check dam as a pond or reservoir object, a plantation as a land-use change).
- **A concept map:** KG concept → simulator variable, with unit and aggregation. For example:
  - recharge → SWAT groundwater recharge;
  - ET → actual ET;
  - storage → shallow aquifer storage;
  - soil moisture → soil water;
  - crop yield → the crop model's yield.
  - Variable names are to be checked against the model version used.
- **Concepts no simulator represents** (migration, debt, distress sale): listed as such, so the spec says what the simulation cannot settle (research area C4).

KGLens gains `suggest_simulation(question or edges, context)`. Building the SWAT input pipeline itself is helper problem H6.

---

## 8. Explanations as a capability

**What exists.** For analysts, in English:
- every with-KG answer cites edges and rules;
- every SEFT rule has a derivation;
- the KG clarification explains paths and signs.

That is raw material, not yet a capability.

**What to add**
1. **A structured explanation object** per answer: claim → the edges and rules it rests on → the data values or observations that support it → the contexts in which it holds. It is built from the run's citations and the code's outputs, rendered in the browser, and each step can be challenged.
2. **Challenges.** A steward who disputes a step creates a community statement against that edge or rule, in the instance format that already exists (`entity-data/community_statements`). This feeds step 1's review and research area B. It is stored with the run; there is no write-back to entity-data until an intake process exists (helper problem H2).
3. **Explaining ambiguity:** when the answer is "it depends" or "the graph does not know", say on what, and what would settle it (step 4's question, or step 7's simulation).
4. **Steward language** (helper problem H8):
   - plain-language and Hindi or Marathi versions generated from the structured object, using the KG's aliases as a glossary;
   - tested with stewards for understanding, trust and useful challenges.

---

## Routing: kind and intent

What-if and hidden concepts are not new route kinds. The router's `kind` (`kg_only`, `data_only`, `kg_and_data`, `out_of_scope`, plus `needs_place`) says **which resources** answer the question: the KG, the data, or both through code. What-if and hidden-concept questions cut across that:

| Intent | `kg_only` | `kg_and_data` |
|---|---|---|
| `what_if` | Sign propagation: what follows from a change, in a kind of place | Empirical analogues: places that went through the change, matched on confounders |
| `hidden` | The evidence channels for a hidden concept, in general | Inference for a named place, from data channels and observations |
| `why`, `relate`, `where`, `describe` (today's questions) | As now | As now |

So the router gains a second field, `intent`, next to `kind`:
- **The kind** still decides whether code is written, and which place checks apply.
- **The intent** decides:
  - which KGLens queries the planner reaches for (`what_if`, `infer_hidden`, `bind_observation`);
  - the answer template (state ambiguity for what-if; give likely, possible or unlikely and the next question for hidden concepts);
  - the extra checks;
  - whether `suggest_simulation` may run after the answer.

Observations (step 4) are not an intent: any question can carry them.

The browser's question-type badges stay as they are (they show the kind); the intent is shown beside them.

---

## Order of work

1. Step 1 (review decisions with you, for both graphs), then step 2 (SEFT refactor) and step 2b (proposals to SEFT), because every later step should build on the KG that SEFT also uses.
2. Step 3 (schema 0.2), then step 4 (observations), which also gives step 5 its community channels.
3. Step 6, levels 1 and 3, and step 7, which share the ambiguity detection.
4. Step 5 and step 8, with evaluation against ground truth and stewards.
