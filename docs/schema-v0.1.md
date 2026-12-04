# CoRE Knowledge Graph: Canonical Schema v0.1

Dec 3, 2026

## Purpose and status

This schema gives every CoRE knowledge graph one vocabulary: what a variable, context, edge, piece of evidence, derived rule and ground-truth label is, and how each binds to CoRE Stack entities. Version 0.1 settles the elements and their kinds for discussion.

**SEFT is the base.** The schema extends the knowledge files of the SEFT repository (`knowledge/*.json`), and every change to them is tracked in the SEFT correspondence section. WaterKG, Climate RAG and CoRE Insights are conceptual inputs only: they show what kinds of elements the graph must support (ontology keys, study contexts, evidence cards) but are not mapped field by field.

**In scope:** knowledge about social-ecological processes at landscape scale (mechanisms, how they are observed, where they apply, what supports them), the artefacts derived from that knowledge (signal expressions, rules, indices, scenarios, simulation specifications), and the ground truth used to test and revise them.

**Out of scope:** the entity data itself, which lives in the Spatial Entity Model (SEM) and cs-geodata, and every instance-level record: community statements about named places, ground-truth labels, assertions and dated observations. These are stored with the entity data and point to graph elements by id. The graph holds only types of relationships. Presentation is also out of scope (dashboards, reports, plain-language notes).

**Conventions:** element names are in bold where defined; identifiers are snake\_case; *must* marks a rule the validator enforces, *should* a convention. **Encoding** is plain JSON in SEFT's `knowledge/` folder, checked by `python -m seft.cli validate`, with no graph database.

## Design principles

Eleven rules shape every element below.

1. **Grounded three ways.** Every edge traces to evidence (a quote, a simulation run, a panel test, a case). Every concept can be bound to an indicator on an SEM entity type, or is marked community-reported or unmeasured. Every applicability condition is a predicate over variables, not free text, wherever the variables exist.
2. **Concepts are separate from indicators.** Mechanisms describe how the world works and connect concepts. Observation edges describe how we see a concept through a dataset column or a community answer, with that indicator's scale and error.
3. **Variables are typed.** The system-dynamics kind of a variable (stock, flow, ratio, event, static context, condition) fixes which edges it may take part in. Flows change stocks; events are triggered; conditions are asserted.
4. **System archetypes and contexts are fixed on the planning timescale.** Change over time is carried by conditions and their transitions, not by an entity changing its archetype.
5. **Distribution is a dimension.** Any stock or flow can be broken down by actor group (caste, landholding, gender, well depth class), so "who receives the recharge" can be asked of any flow.
6. **Derived artefacts carry their derivation.** Every rule, index, scenario or simulation specification names the edges, thresholds and contexts it uses, so a change to any of them marks the artefact for re-derivation and re-testing.
7. **Evidence counts by independent method family.** Agreement across field studies, panel tests, community reports and different simulators counts as corroboration; five papers using the same simulator with the same defaults count once.
8. **Granularity is decision-relevant.** An archetype or context class is split, or a context variable added, only when the parts would receive a different diagnosis or intervention.
9. **Unknown is a value.** Missing data stays unknown and is never coerced to zero or false; a rule that needs it reports what is missing and which community question would supply it.
10. **Complexity follows the use cases.** The graph is rich enough to say which mechanism acts, in which direction, where, on whom and roughly how strongly. It is not a process specification: no differential equations, no full parameter sets. Magnitude and dynamics beyond that are the simulator's job. A field is added only when a use case (diagnosis, what-if, code generation, simulation selection, ground-truth intake) needs it and extraction can realistically fill it.
11. **Imprecision is recorded, not hidden.** A hand-curated graph like SEFT's can be clean; knowledge extracted from papers, reports and community answers will not be. Every element may be partial, approximate or wrong, and says so: field-level precision, extraction quality and review state are part of the record, and downstream uses weight elements accordingly.

## The elements at a glance

The schema has four layers: what exists (entities, variables, contexts), how it behaves (edges, interventions), why we believe it (evidence), and what is built from it and tested (derived artefacts, assertions, labels).

| Layer | Element | One-line definition | Example |
| --- | --- | --- | --- |
| What exists | **Entity type** | A unit type of the Spatial Entity Model on which variables are measured | micro-watershed (MWS), waterbody, village, panchayat, tehsil, drainage line, farm parcel, forest stand |
| What exists | **Variable** | A real-world quantity or state of an entity, typed by kind | groundwater storage (stock) |
| What exists | **Dimension** | A breakdown a variable can carry, from a closed value tree | `extraction{actor_group=marginal_farmer}` |
| What exists | **Operator** | A derived temporal or statistical form of a variable | `trend(groundwater_depth)`, `frequency(drought)` |
| What exists | **Indicator** | A computable column or expression on CoRE Stack data for one entity type | `soge_stage`, `ci_mean` |
| What exists | **Community input** | A variable value obtainable only by asking a steward or community | depth to water after the monsoon |
| What exists | **Threshold** | A value of a variable at which behaviour or classification changes, with the context it applies in | SoGE 70% (semi-critical) |
| What exists | **Context** | A predicate over variables that says where something applies | `aquifer = hard_rock and rain_norm < 900` |
| What exists | **System archetype** | A production or livelihood system operating in an area, held as a share of the entity's area; habitats (later) are defined the same way | groundwater-irrigated, forest fringe, pastoral |
| How it behaves | **Mechanism edge** | A causal influence between concepts, with sign, shape, lag, spatial relation and the contexts it applies in | cropping intensity ↑ → extraction ↑ |
| How it behaves | **Accumulation edge** | A flow filling or draining a stock | recharge → groundwater storage (+) |
| How it behaves | **Observation edge** | How a concept shows up in an indicator or community input, with scale and reliability | groundwater stress → `soge_stage` (block → MWS) |
| How it behaves | **Definitional edge** | An identity or formula between variables | SoGE = extraction ÷ extractable recharge |
| How it behaves | **Structural edge** | Specialisation or derivation between variables | `crop_yield{crop=rice}` specialises `crop_yield` |
| How it behaves | **Intervention** | A lever that acts on variables, with placement rules and an owner | farm pond, desilting, grazing rules |
| Why we believe it | **Evidence** | One item supporting, contradicting or qualifying an element, with its method family and source | a verbatim quote from a paper; a SWAT run; a CSO case |
| What is built and tested | **Derived artefact** | A signal, rule, index, scenario or simulation specification, with its derivation | rule `groundwater.over_extraction` |
| What is built and tested | **Assertion** | The claim that a condition holds on an entity over a time window, by a rule or a person | over-extraction holds on MWS 12\_313424, 2017–2024 |
| What is built and tested | **Transition** | A change in a condition on an entity between two windows, with its attributed cause if known | drought-stressed → drought-protected after 12 new ponds |
| What is built and tested | **Ground-truth label** | An assertion from an external source used to test rules | a steward confirms over-extraction; a CSO case reports livestock decline |
| How it behaves | **Loop** | A named feedback cycle through at least one stock | deforestation → recharge ↓ → drinking-water stress → fuelwood pressure |

## Variables

A **variable** is a real-world quantity or state of an entity. It is a concept: mechanisms are written between variables, and datasets reach them only through observation edges. Two mentions name the same variable if and only if their keys are identical.

### Identity

A variable's key follows WaterKG's form `operator(base{dimension=value, …})`. The base comes from a curated catalogue; dimensions and the operator are optional.

- `groundwater_storage` (base only)
- `extraction{source=groundwater, actor_group=marginal_farmer}` (base with dimensions)
- `trend(groundwater_depth)` (operator applied)

Each base carries: **kind** (below), **unit dimension**, **orientation** (which direction counts as more; `groundwater_depth` rises as water falls, so "groundwater level" maps to it with a sign flip), **temporal class** (static, annual or sub-annual, as in the SEM), **entity types** it is defined on, **domain**, **lever** (who can change it on a planning timescale: exogenous, state, household, collective or government), allowed dimensions, aliases, a one-paragraph definition and sources.

**Aliases** are a list of other names for the variable: words farmers, agencies and datasets use, in English or in local languages, for example `["wells dried", "borewell failure", "hand pumps dry"]` for `well_failure`, or `["sukha", "drought-prone"]` for `drought`. They are used to find a variable from a phrase in a query, a community answer or a document, and to propose matches during extraction. They do not establish identity: identity comes only from the key, so a mention that matches an alias is a candidate for review, not a merge. One alias may point to several variables ("water stress" matches several conditions); search returns all of them and the caller chooses.

### Kinds

Every base has exactly one kind. The kind fixes which edges the variable may take part in and which responses an edge may describe.

| Kind | Definition | Takes part in | Response words | Examples |
| --- | --- | --- | --- | --- |
| **Stock** | An amount that accumulates and changes only through flows | target of accumulation edges; source of mechanism edges | increase, decrease | groundwater storage, waterbody volume, silt in a tank, soil organic carbon, tree biomass |
| **Flow** | A rate per unit time into or out of a stock | source of accumulation edges; source and target of mechanism edges | increase, decrease, no change, non-monotonic | rainfall, recharge, groundwater extraction, ET, runoff, deforestation rate, fodder harvest |
| **Ratio** | A quantity computed from stocks and flows, with no accumulation of its own | definitional edges; source and target of mechanism edges | increase, decrease | stage of groundwater extraction, cropping intensity, runoff ratio |
| **Event** | An occurrence with onset, duration and severity, often triggered when a variable crosses a threshold | target of mechanism (trigger) edges; source of mechanism edges | incidence, reduced incidence | drought, flood, forest fire, crop failure |
| **Static context** | A property fixed on planning timescales | conditions mechanism edges through contexts; rarely an edge endpoint | (not a response) | aquifer type, terrain class, rainfall regime, hydrologic soil group |
| **Condition** | A qualitative state of an entity that holds, does not hold, or is unknown, defined over other variables | target and source of mechanism edges; asserted on entities | holds, does not hold | groundwater stress, drought-protected, pasture degraded, elite capture of a commons |

A mechanism edge *should not* target a stock directly: in system-dynamics terms a stock changes only through its flows. Literature often states such shortcuts ("deforestation lowers the water table"). They are allowed, flagged `shortcut`, and expanded through a flow when the flow is known (deforestation → recharge ↓, recharge → storage).

### Conditions

A **condition** is what a stress or opportunity asserts. It is boolean on an entity over a time window: holds, does not hold, or unknown. Intensity (0–100, as SEFT grades it) is an attribute of an assertion, not of the condition.

Each condition carries:

- **polarity:** stress or opportunity;
- **affects:** the system archetypes or production systems it bears on (agriculture, livestock, NTFP and forest, fishery, waterbodies, households);
- **defined over:** the concept variables and thresholds that make it hold, stated at concept level ("extraction exceeds extractable recharge, or storage falls in most years"); how it is detected from data is a rule, which is a derived artefact;
- **role:** *observed* (experienced directly by communities, like livestock decline) or *causal* (an upstream condition that explains an observed one, like fodder shortage), following the CSO stress taxonomy. Causal conditions connect to observed ones by mechanism edges.

Social conditions (elite capture, weak collective action, exclusion from a scheme) are conditions like any other. Most are observable only through community input.

### Dimensions

A **dimension** is a closed tree of values a variable can be broken down by; a variable with a restriction specialises the unrestricted one (`crop_yield{crop=rice}` → `crop_yield{crop=cereal}` → `crop_yield`). The v0.1 trees are WaterKG's eight (crop, season, water source, sector, technology, actor group, chemical constituent, drought type) plus taxon (for species presence, as in Avian-KG) and land-use class.

**Actor group** carries distribution. Its tree covers social category, landholding class, gender of household head, well-depth class and position (upstream or downstream, head or tail of a command). Any stock or flow that allows it can be asked "how much, for whom".

### Operators

An **operator** derives a quantity from a variable over time or space: trend, mean, anomaly, percent of normal, variability, frequency, return period, episodes, onset and spatial sum (WaterKG's set). A derived variable never merges with its input. Evidence attaches to the least-derived form unless the source explicitly measures the trend or anomaly.

### Indicators

An **indicator** is a computable expression on CoRE Stack data for one entity type, in SEFT's expression language (`mean(ci.cropping_intensity)`, `slope(cumsum(hydro.welldepth))`). It records its entity type and native resolution, time window, unit, source datasets with versions (lineage from STACD), known biases (the CS issue numbers), and whether rules may use absolute thresholds on it or only pooled percentiles. Indicators appear only at the indicator end of observation edges and inside signals; they never take part in mechanism edges.

### Community inputs

A **community input** is a question whose answer supplies a variable that no dataset provides. It records the question id, answer type, the variable it informs, the entity type it is asked about and who answers (steward, community meeting, Gram Sabha). Until answered, its value is unknown and changes no verdict.

## Thresholds

A **threshold** is a value of a variable or indicator at which behaviour or classification changes. Thresholds are first-class elements, not numbers buried in rules, because they are what ground truth most often revises.

There are three kinds, and the distinction decides who may change them:

| Kind | What it marks | Changed by | Example |
| --- | --- | --- | --- |
| **Mechanistic** | Where a process changes behaviour | New evidence only (literature, simulation, panel test) | Antecedent moisture above 52.5 mm in five days raises the runoff curve number (SCS-CN); soil-moisture patches of 10–40 km organise convection |
| **Normative** | A boundary set by an agency or standard | The issuing agency | CGWB SoGE categories at 70%, 90% and 100%; the 2016 drought manual's dry-spell definition |
| **Detection** | The cut-off a rule uses to decide a condition from an indicator | Tuning against ground truth, with the change recorded | `kharif_rain_share < 0.66` in SEFT's rainfall-limited setting; `ci_mean ≥ 1.5` for high cropping intensity |

Each threshold records: the variable or indicator it is on, value, unit, direction (above or below is bad), an optional severe value (SEFT grades 0.5 at the threshold to 1 at the severe value), the context it applies in, its kind, its source, and for detection thresholds whether it is absolute or a pooled percentile (for biased indicators). A detection threshold that tuning moves far from every mechanistic or normative threshold on the same variable is a flag for review: it may be absorbing a missing context variable.

## Contexts and system archetypes

A **context** is a predicate over variables that says where something applies: a mechanism edge, a threshold, a rule, an intervention. Contexts are how a finding from one landscape is tested for transfer to another. An entity's setting (its context classes and archetype shares) is fixed on the planning timescale; change over time is carried by conditions.

### Contexts

A context has a **measurable part**, a predicate over variables that can be evaluated on any entity (`aquifer = hard_rock and rain_norm < 900`), and an optional **unmeasured part**, text with an embedding for conditions no dataset covers ("weak synoptic forcing", "strong panchayat leadership"). It records:

- **parent:** contexts form a hierarchy; a child inherits its parent's predicate and adds to it (Climate RAG's Sahel wet season → daytime and night-time children);
- **conditioning variables:** the subset of variables a finding is most sensitive to, which get extra weight when matching (Climate RAG's background wind for soil-moisture–rain feedback);
- **origin:** stated in the source, derived from spatial data for the study area, or set by a rule author.

Matching an entity against a context evaluates the measurable part exactly and compares the unmeasured part by similarity. A match report keeps three numbers apart: how much of the context could be evaluated (coverage), whether the evaluated part holds, and how similar the rest is. Low coverage is not the same as low similarity.

**Context classes** are named partitions used everywhere, from SEFT's dimensions: rainfall regime (semi-arid, dry sub-humid, humid), aquifer, terrain, groundwater category and canal access, plus the NBSS-LUP agro-ecological region and ACWADAM aquifer typology from CoRE Insights. Each class is a context whose predicate is the class rule.

### System archetypes

A **system archetype** is a production or livelihood system operating in an area: rainfed dryland, rainfed sub-humid rice, groundwater-irrigated, canal-irrigated, tank-irrigated, forest fringe, tree crops, pastoral, peri-urban. Unlike a context class, an entity holds a *mixture* of archetypes, each as a share of its area, computed by a share rule over indicators and normalised to 100%. An archetype is *present* above its `present_at` share.

Archetypes gate where conditions are checked (`sys_gw_users`: groundwater-using systems hold at least 10% of the MWS) and say which systems a condition affects. Shares are computed over a reference window, so an archetype is fixed for an assessment even though the underlying land use can change between assessments.

**Habitats** will follow the same pattern when the Avian-KG work is linked to the CoRE Stack: an entity holds a mixture of habitats, each a share of its area from a share rule (an MWS might be part open dry deciduous forest and part riverine). Habitat rules are not written in v0.1; the element is reserved so that ecological mechanisms (a bird order uses a habitat, a habitat is composed of plant architectures) can later be gated on habitat shares the way agricultural ones are gated on archetype shares.

### Splitting and adding

Four revisions change the partition, and each needs a recorded justification:

1. **Split an archetype or context class** when its members receive the same diagnosis today but ground truth shows two groups that need different diagnoses or interventions.
2. **Add a context variable** when no existing variable separates the hits from the misses of a rule.
3. **Merge** two classes or archetypes that never lead to different decisions.
4. **Move a class boundary** when the evidence supports a different cut-off.

The justification names the labels or evidence that motivated it and the decision it changes (principle 8). A split that changes no decision is not made.

## Edges

An edge is a typed, directed link between two elements. There are five kinds; mechanism edges carry the science, observation edges carry the measurement, and the other three keep the graph consistent.

| Kind | From → to | Meaning | Example |
| --- | --- | --- | --- |
| **Mechanism** | variable → variable (not a stock, unless flagged shortcut) | A change in the source causes or is associated with a change in the target | cropping intensity ↑ → groundwater extraction ↑; rainfall ↓ → drought incidence ↑; fodder shortage holds → livestock decline holds |
| **Accumulation** | flow → stock | The flow fills (+) or drains (−) the stock | recharge → groundwater storage (+); extraction → groundwater storage (−) |
| **Observation** | variable → indicator or community input | How the variable shows up in data, with scale and reliability | groundwater stress → `soge_stage`; cropping intensity → `ci_mean` |
| **Definitional** | variables → variable | An identity or formula | stage of extraction = extraction ÷ extractable recharge × 100 |
| **Structural** | variable → variable | *specialises* (a restricted variable to its parent) or *derived from* (an operator form to its input) | `crop_yield{crop=maize}` specialises `crop_yield{crop=cereal}`; `trend(rainfall)` derived from `rainfall` |

### Mechanism edges

Every mechanism edge is stored in **canonical direction**: the source rises, occurs or holds (WaterKG). "Deficient rainfall lowers yields" is stored as rainfall increase → yield increase, keeping the source's phrasing in `reported_as`. The source's kind fixes the trigger word and the target's kind restricts the response (variable kinds table).

| Attribute | Values | Notes |
| --- | --- | --- |
| relation | `<trigger>_leads_to_<response>` | e.g. `increase_leads_to_decrease`, `increase_leads_to_incidence`, `holds_leads_to_holds` |
| claim type | causal, associative | An association is not promoted to causal by repetition |
| shape | monotone, threshold, saturating, inverted-U, U-shaped | A threshold shape points to a Threshold element |
| magnitude | a desired form for the edge (absolute, percent or elasticity), plus each form a source reports, kept as reported | Optional; converted to the desired form only when the conversion is defined; may differ by context |
| lag and timescale | a value and a unit: 1 month, 1 season, 1 year, 2 years; never a calendar year | Years belong to instance data, not the graph; the lag says how long after the cause the effect appears |
| spatial relation | same entity, contains or within, upstream → downstream, zone of influence band, proximity, remote | The SEM relation types; a cross-entity edge names both entity types |
| applies in | one or more contexts | Absent means not yet known, not "everywhere" |
| conditioned by | variables the effect is most sensitive to | Drives context matching and suggests where to split |
| distribution | the actor-group dimensions the effect differs across | e.g. recharge benefits deep-well owners first |
| confidence | high, medium, low | Derived from evidence (Evidence section), never typed by hand |
| status | proposed, reviewed, retired | Retired edges stay with the reason, so derivations can be traced |

The same pair of variables may carry several mechanism edges with different signs in different contexts. That is the expected state for land–atmosphere and many groundwater relations, not a contradiction. A contradiction is two edges with opposite signs whose contexts overlap; it is queued for review.

**Context effects.** Some knowledge does not cause a change but alters how strongly an edge acts: hard rock turns each unit of storage lost into a larger fall in the water level; deprivation makes the same forest loss hurt livelihoods more. These are not edges. They are `context_effects` on the edge they modify, each with a context expression, the variables it reads, an effect (amplifies or dampens) and its reasoning. Downstream uses decide what to do with them: a rule can raise intensity, a what-if answer can widen its expected range.

### Observation edges

An observation edge carries what a rule needs to trust an indicator:

- **sign:** whether the indicator rises with the variable;
- **scale:** the indicator's native entity type and resolution against the variable's (SoGE is assessed per block and assigned to every MWS in it);
- **reliability:** a measured error where one exists (the IndiaSAT cropping classifier's F1 of 0.88), otherwise a stated qualitative judgement;
- **bias:** known systematic errors, with their issue numbers (the negative bias of modelled water-level change, CS-67), and whether only pooled percentiles may be used;
- **window:** the years over which the indicator is valid.

A directly measured variable still gets an observation edge, near-identity but with its error, so measurement error is never invisible. A variable with no observation edge can only be supplied by a community input or left unknown.

For a community input, reliability is the likelihood ratio each answer carries for the condition, as SEFT's `questions.json` already records (well depth stable: likelihood ratio 0.4 for over-extraction).

### Cross-entity edges and instance data

Many mechanisms run between entities: recharge in an upstream MWS feeds a downstream waterbody; a forest on the ridge recharges wells in the valley; a canal command spills into the next tehsil. A mechanism edge whose cause and effect sit on different entity types *must* name both types and the SEM relation that links them (upstream → downstream on the drainage graph, containment, zone-of-influence band, proximity within a distance). The relation is what lets a rule or a query find the partner entity: for an MWS, "the MWS upstream of it" or "the forest stands within 2 km uphill".

The graph stores only **types of relationships**. "MWS deforestation ↑ → MWS groundwater stress ↑" and "MWS deforestation ↑ → downstream MWS groundwater stress ↑" are two edges of the same pair of variables, distinguished by their spatial relation, and both can exist. The graph never names a particular MWS or year.

Statements about named places live with the entity data as **instance records**. "The uphill forest helps recharge groundwater here" is a community statement on a pair of entities (or on one entity and a described neighbour). It is stored with those entities and linked by id to the edge type it instantiates: tree cover → groundwater recharge, upstream → downstream. Labels, assertions and dated observations are stored the same way.

Instance records are how the graph learns. Many records linked to one edge become evidence for it, or against it. Where they agree only in some settings, they enrich it: if statements and labels support the upstream → downstream recharge edge only in basaltic aquifers, the edge gains `applies_in: aquifer = basalt`. A statement with no matching edge type is a candidate new edge.

### Joint effects

The schema has no contingent edges (an effect that occurs only when two causes act together). Where a joint effect matters, it is written through a **condition** that holds when both causes are present, and a mechanism edge from that condition: "high cropping intensity on a hard-rock aquifer with no canal" is a condition, and the condition → extraction-pressure edge carries the effect. This keeps every edge binary and every combination named, testable and reusable.

## Interventions and transitions

An **intervention** is a lever someone can pull: a structure, a practice, a rule or a scheme. It enters the graph through **acts-on** edges, which are mechanism edges whose source is the intervention (desilting → waterbody volume ↑; groundwater-use rules → extraction ↓). From there, what-if reasoning follows ordinary mechanism and accumulation edges, so an intervention's downstream and distributional effects use the same knowledge as diagnosis.

Each intervention records:

- **side:** supply or demand, and its category (from SEFT's `interventions.json`);
- **owner:** who can implement it (household, collective, panchayat, government), matching the lever field of variables;
- **placement rules:** site suitability over site layers (slope, stream order, catchment, distance to drainage, land use, soil) and landscape fit over contexts and archetypes (`suits`, `avoid`);
- **addresses:** the conditions it responds to;
- **schemes:** MGNREGA and other programmes that can fund it;
- **cautions:** known side-effects, as mechanism edges where they are causal (added storage → cropped area ↑ → extraction ↑, the rebound the socio-hydrological model reports).

A **transition** is a change in a condition on one entity between two time windows: an MWS moving from drought-stressed to drought-protected after waterbodies are built, or a tank from silted to functional after desilting. Transitions are not edges between concepts; they are pairs of assertions on an entity, with an optional attributed cause (an intervention and the date it was implemented) and the evidence for the attribution (a difference-in-differences estimate, a field validation). Transitions observed across many entities become evidence for the mechanism edges that explain them.

## Evidence and provenance

An **evidence** item is one piece of support for, against or qualifying an edge, threshold, context or intervention. Confidence is computed from evidence, never typed by hand, so that adding a paper or a label changes it in a traceable way.

### Method families

Every item belongs to one method family. Corroboration is counted across families, and within the simulation family across model families.

| Family | What it is | Example source |
| --- | --- | --- |
| Field measurement | Direct observation or experiment in the field | piezometer records; Madhya Pradesh desilting field validation |
| Panel or quasi-experimental | Effects estimated from observational data with a counterfactual | farm-pond difference-in-differences on 1,999 ponds |
| Process simulation | Output of a process model; records the model family and version | SWAT, MODFLOW, LISFLOOD, WRF, a forest growth model |
| Learned model | Output of a statistical or ML model | the socio-hydrological framework's learned seasonal models |
| Synthesis | A review or meta-analysis | a systematic review of land-cover effects on rainfall |
| CSO case | A civil-society case report of a stress, its causes and interventions | the 262 case studies from 10 CSOs |
| Community or steward report | A statement from a community meeting, steward or Gram Sabha | a steward's answer to a community question |
| Expert judgement | A domain expert's stated assessment | SEFT's `expert_judgement` thresholds |
| LLM elicitation | An LLM's statement from its own knowledge; records model and date | SEFT's causal graph as first drafted |

Two items are **not independent** if they come from the same study, the same dataset, or the same simulator family with the same default parameters. Non-independent items count once.

### Fields

Each item records: the element it bears on; **stance** (supports, contradicts, qualifies); **method family** and, for simulations, **model family**; the **study context** (a Context for where and when the evidence was produced); **source** (DOI or report, section, page, source-block id) with a **verbatim quote** checked against the source text where the source is a document; **strength** where reported (effect size, n, p, or a qualitative rating); and **who added it** (a person, or an extraction pipeline with its version and prompt).

A paper that ran a simulation is a process-simulation item, not a field item, even if its text does not say so prominently; extraction must record the method family the paper actually used.

### Confidence

Confidence keeps SEFT's three levels and makes them computable:

- **high:** supported by at least two independent families, at least one of them not simulation, LLM or expert judgement, with no unresolved contradiction in an overlapping context;
- **medium:** supported by one family with direct evidence, or by two families that are both simulation, expert or LLM;
- **low:** supported only by LLM elicitation or expert judgement, or contradicted in an overlapping context.

These cut-offs are configuration, not schema. They live in one settings file with the reliability weights for evidence and labels and the weights for matching unmeasured contexts, and all of them are tuned against ground truth the way detection thresholds are. LLM-elicited edges (the SEFT starting graph) enter at low confidence and rise only as other families confirm them.

## Imprecision, errors and knowledge gaps

Knowledge extracted from papers, reports and community answers will rarely fill every field, will sometimes resist unit conversion, and will sometimes be wrong. The schema handles this with five mechanisms, so that partial knowledge can enter the graph early and be refined without being mistaken for settled knowledge.

### 1. A minimal valid record

Only a few fields are required; everything else may be missing and is then unknown, not defaulted.

| Element | Required | Expected when the source gives it | Optional |
| --- | --- | --- | --- |
| Mechanism edge | source and target variable (catalogue or provisional), sign (or `unclear`), one evidence item with a source pointer | claim type, applies-in context, spatial relation | shape, magnitude, lag, conditioned-by, distribution |
| Variable | key (or provisional name), kind | unit dimension, orientation, entity types | dimensions, lever, aliases |
| Threshold | variable, value, direction, kind | unit, context, source | severe value |
| Evidence | element, stance, method family, source pointer | verbatim quote, study context | strength, model family |
| Label | entity, condition, polarity, source type | time window, scope | intensity |

A mention that matches no catalogue key becomes a **provisional variable**, usable in edges but queued for review, as WaterKG queues unmapped bases.

### 2. Precision on every field

Any field value can carry a **precision** tag:

- **exact:** a value with a unit, as stated;
- **approximate:** a value the source hedges ("about 2 m");
- **range:** low and high values;
- **qualitative:** an ordinal word (weak, moderate, strong; low, high);
- **as reported:** the source's words kept verbatim because they could not be normalised;
- **unknown.**

Units are stored as reported, with a converted value only when the conversion is defined (mm/yr to m/yr). When it is not (m³/yr against mm/yr without an area), the field records `not_convertible`, and comparisons treat the two values as incommensurable rather than forcing them.

### 3. Extraction quality, separate from scientific confidence

Two questions are kept apart: *did we read the source correctly?* and *is the claim true, and where?* The first is the **review state** of each element and evidence item:

| State | Meaning | Used by rules and what-if |
| --- | --- | --- |
| raw | produced by an extractor or an agent, unchecked | no; visible for review |
| validated | automatic checks pass: quote found verbatim, key valid, unit parsed, relation allowed for the variable kinds | yes, with reduced weight |
| reviewed | checked by a person against the source | yes |
| rejected | wrong reading of the source; kept with the reason | no |

Scientific confidence (the Evidence section) is computed only from validated and reviewed evidence. A rejected item stays in a quarantine list with its reason, so the same error is not re-extracted.

### 4. Reliability of evidence, labels and community answers

Each evidence item and label carries a **reliability** from its source type and review state, used as a weight wherever items are combined. Community answers already carry likelihood ratios in SEFT, with priors and a confidence shrink (`questions.json`, `assessment`). Conflicting items are never deleted: a contradiction is recorded as a second item with the opposite stance, and conflicting labels on one entity are both kept until adjudicated, with the rule and reason recorded.

### 5. A knowledge-gap register

Gaps are a derived artefact, listed rather than discovered by accident: edges with `unclear` sign, edges with no context, edges a rule depends on that have only low confidence, variables with no observation edge, thresholds with no source, provisional variables. Each gap is ranked by how many rules, indices and decisions depend on it, and points to what would close it: a literature search, a panel test, a simulation run, or a community question.

### How the use cases treat imprecision

- **Diagnosis rules** use only validated or reviewed elements, and report which inputs were unknown.
- **What-if reasoning** propagates `unclear` signs as ambiguous outcomes instead of guessing, and says which edge would resolve them.
- **Simulation specifications** turn approximate and range magnitudes into parameter ranges for ensembles.
- **Code generation** checks that every variable it uses has an observation edge to an available indicator, and asks for a community input where it does not.
- **Ground-truth intake** treats a disagreement on an element with low precision or low review state as a reason to refine the element first, before revising rules built on it.

## Derived artefacts

A **derived artefact** is anything built from the graph to run on data or to drive another tool. Each carries a **derivation**: the edges, thresholds, contexts, indicators and community inputs it uses, the graph version it was built from, who or what built it (a person, or an agent with its model and prompt version), and its latest test against ground truth. When any referenced element changes, the artefact is marked stale and is re-derived or re-tested, as STACD reruns only the pipeline branches whose inputs changed.

| Artefact | What it is | Built from | Example |
| --- | --- | --- | --- |
| **Signal** | A graded test of one indicator, or a boolean expression, on one entity | an observation edge, a threshold, a context | `s_soge_stage`: `soge_stage` above 70, severe at 100 |
| **Rule** | A trigger expression over signals that asserts a condition on an entity, with an intensity expression and an archetype gate | a path of mechanism edges ending in the condition, plus the signals for its variables | `groundwater.over_extraction` |
| **Index** | A continuous score combining indicators, weighted by the graph | mechanism edges into a target condition, their signs and confidence | a groundwater-risk index written as CoRE Lens code |
| **Scenario** | A proposed set of interventions with placement, for what-if reasoning | interventions, placement rules, contexts | ponds placed upstream of a stressed waterbody in three MWS |
| **Simulation specification** | The inputs, parameter defaults and ensemble a simulator should run | a scenario, the variables a simulator needs, community inputs, the graph's plausible ranges | a LISFLOOD ensemble over three crop maps consistent with community answers |

### Rules

A rule is the detection side of a condition. It records:

- **asserts:** the condition it decides;
- **pathway:** the mechanism edges it relies on, which justify why these signals indicate this condition (a causal pathway in CoRE Insights' terms);
- **signals by role:** system (the archetype gate), stress or driver (the variables on the pathway), context (the conditioning variables), exactly as SEFT lists them;
- **trigger:** a boolean expression over signals;
- **intensity:** an expression over signal grades, 0–100, with a `severe_at` level;
- **public note:** plain words naming the signals, for stewards.

A signal used by a rule *must* trace to an observation edge from a variable on the rule's pathway, or to a context the pathway's edges apply in. A signal that traces to neither is a correlation without a mechanism; it is allowed only when flagged `empirical`, and it is the first place to look when a rule fails on new ground truth.

### Simulation specifications

A simulation specification is how the graph decides what to simulate. It names the simulator, the scenario, the input layers to generate and the parameter defaults to use, and for each input the graph cannot pin down (an unobserved crop pattern, an unknown well-depth distribution) the plausible range and the community input that would narrow it. Results come back as process-simulation evidence on the edges and magnitudes they test, tagged with the simulator's model family, closing the self-improvement loop without counting one simulator's assumptions as independent support.

## Assertions and ground truth

An **assertion** says a condition holds, does not hold, or is unknown on one entity over a time window. Rules make assertions; so do people. A **ground-truth label** is an assertion from a source outside the rule, used to test it.

Every assertion records: entity key and type, condition, time window, value (holds, does not hold, unknown), optional intensity (0–100), and who asserted it. For a rule that means the rule id and version and the signals that fired; for a person, the source type, the source document or form,.

Labels add three fields:

- **source type and reliability:** CSO case report, steward label from a Commons Connect form, Gram Sabha resolution, field validation, expert review;
- **scope:** which pathway or condition the label confirms or denies, since a case report that names livestock decline from water scarcity says nothing about forest degradation in the same MWS;
- **polarity:** positive and negative labels are both stored explicitly; the absence of a label is not a negative. SEFT's vulnerability rule shows why: with no negative labels, false alarms cannot be measured.

### Disagreements and revisions

When a rule's assertion and a label disagree, the intake process records a **disagreement**, a diagnosis of where the fault lies, and a proposed revision. A fault may lie in the graph or only in a derived artefact. The intake should prefer the smallest fix that explains the labels: a signal or rule fix when the mechanism is right but its detection is off, a graph fix when the mechanism itself is missing, wrong or unconditioned. A graph fix re-derives every artefact that depends on it. Each fault category maps to a named element, which is what makes the intake auditable:

| Fault | Fixed in | Element revised | Typical evidence |
| --- | --- | --- | --- |
| Detection threshold too strict or too loose | derived artefact | signal threshold (detection kind) | hits and misses separated along the same indicator |
| Rule logic wrong | derived artefact | rule trigger, archetype gate or intensity | the same signals separate hits from misses in a different combination |
| Weak signal for the right variable | derived artefact | signal: another indicator, or a community input | a different observation of the same variable separates hits |
| Missing context variable | graph, then rules | context on the edge, then the rule's context signals | no existing variable separates hits from misses; a candidate does |
| Archetype or class too coarse | graph, then rules | system archetype or context class (split), then rule gates | two groups inside one class need different decisions |
| Missing mechanism | graph, then rules | new mechanism edge, then a rule pathway | the label's stated cause is on no pathway to the condition |
| Edge wrong in this context | graph, then rules | mechanism edge (context restricted, or a new edge with the opposite sign) | the effect reverses in a definable setting |
| Indicator wrong or biased | graph and signal | observation edge, indicator, signal | the indicator disagrees with field data here |
| Label wrong or out of scope | label | label (rejected, with reason) | the source does not support the claim on rereading |

Every revision is versioned with the labels that motivated it, its effect on the labelled set, and its effect on the share of a reference sample where the rule fires. That is the format of SEFT's `changes.md` made uniform. Revisions chosen while looking at the labels they are scored on are marked as in-sample until confirmed on new labels.

## Loops and functional types

A **loop** is a cycle of mechanism and accumulation edges that passes through at least one stock, or through a condition defined over a stock. A **functional type** is a named loop: a recurring feedback structure that explains why a set of conditions appears together and where an intervention can break it. Today functional types surface only indirectly in SEFT, as archetypes (irrigation expanding on a stressed aquifer) or as conditions (drinking-water stress in headwater MWS with deforestation); the Loop element makes them explicit.

### Fields

- **id and name:** the name is the functional type's, in plain words a steward can use;
- **edges:** the ordered member edge ids, closing back on the first;
- **polarity:** computed as the product of the member edges' signs: *reinforcing* when positive, *balancing* when negative, *unclear* if any member sign is unclear;
- **active in:** the contexts and archetype shares where every member edge applies, computed as the intersection of their contexts; a loop is not active where any one link is absent;
- **timescale:** the slowest member lag (season, years, decades), so a what-if answer says when the loop bites;
- **produces:** the conditions the loop drives;
- **breaks:** interventions that act on a member edge or variable, with which link each one weakens;
- **activity rule:** optional; a rule that asserts the loop is active on an entity, when it is active there and its key conditions hold;
- **evidence and status:** support for the loop as a whole (a paper or a CSO case describing the feedback), beyond the support for each edge; who proposed it (a person, or a cycle-finding run) and its review state.

### Finding and naming loops

Loops are found mechanically and named by people. Cycle enumeration runs over the typed graph, limited to simple cycles up to about six edges, and keeps only cycles whose members' contexts overlap, since a loop exists only where all its links act together. Candidates are reviewed: a cycle becomes a named functional type when it explains co-occurring conditions seen in ground truth, or when an intervention decision depends on it (principle 8).

### Examples

| Functional type | Cycle | Polarity | Produces | Breaks |
| --- | --- | --- | --- | --- |
| Forest–recharge decline | deforestation ↑ → recharge ↓ → groundwater storage ↓ → drinking-water stress holds → fuelwood and grazing pressure on remaining forest ↑ → deforestation ↑ | reinforcing | drinking-water stress; forest degradation | catchment protection, fuelwood alternatives, piped drinking water |
| Competitive deepening | groundwater storage ↓ → shallow-well failure → borewell deepening (by farmers who can afford it) → extraction ↑ → storage ↓ | reinforcing; unequal by well-depth class | over-extraction; loss of access for shallow-well owners | collective groundwater rules, limits on new borewells |
| Storage rebound | water storage ↑ → cropped area ↑ → extraction ↑ → storage ↓ | balancing (erodes the intervention's benefit) | lower-than-planned gains from new structures | crop-water budgeting agreed alongside the structure |

The storage rebound is the feedback the socio-hydrological model quantifies (cropped area up to 18.9% higher with added storage). It is why a what-if answer for a new structure should name the loop, not just the first-order gain.

## Worked example: groundwater over-extraction

SEFT's rule `groundwater.over_extraction`, rewritten in the schema (SEFT commit a77407d on the waterbody-atlas branch; the groundwater balance as a share of rainfall, dg\_share, replaced the modelled water-level trend in bd487f5), shows every element in use and one gap the schema makes visible: the flow that drives the stress, groundwater extraction, has no indicator at MWS level.

**Variables.** Rainfall and recharge (flows), groundwater extraction (flow, with actor-group dimension), groundwater storage (stock), cropping intensity (ratio), stage of groundwater extraction (ratio), aquifer type (static context), and the condition *groundwater over-extraction* (stress; affects groundwater-irrigated and tree-crop systems; defined as extraction approaching or exceeding extractable recharge, or storage falling in most years).

**Edges.**

| Kind | Edge | Applies in | Evidence (family) |
| --- | --- | --- | --- |
| Mechanism | rainfall ↑ → recharge ↑ | all | CGWB methodology (synthesis) |
| Mechanism | cropping intensity ↑ → extraction ↑ | no canal and no river | expert judgement; to be tested on the CoRE panel |
| Accumulation | recharge → groundwater storage (+) | all | definitional |
| Accumulation | extraction → groundwater storage (−) | all | definitional |
| Definitional | stage of extraction = extraction ÷ extractable recharge × 100 | all | CGWB |
| Observation | stage of extraction → `soge_stage` | all; block value assigned to each MWS | CGWB assessments 2011–2020 |
| Observation | groundwater storage → `dg_share`, `dg_neg_frac` | all; pooled percentiles only (bias CS-67) | CoRE water balance |
| Observation | cropping intensity → `ci_mean` | all; classifier F1 0.88 | IndiaSAT |
| Observation | extraction → community input (borewell count, pump hours) | all | none yet |

*[Diagram: groundwater over-extraction in the schema · concepts, indicators, rule. See the PDF in this folder.]*

Concepts sit in the top two rows, indicators below them, the rule at the foot. Extraction is the one concept observed only through a community input.

**Thresholds.** `soge_stage` 70 and 100 (normative, CGWB); `ci_mean` 1.5 (detection, expert judgement); `dg_share` and `dg_neg_frac` at pooled percentiles (detection).

**Rule.** The trigger fires when the block stage is high and at least one local sign says this MWS depends on or stresses groundwater (hard rock, high cropping intensity, headwater position, no canal or river, or falling storage), or when both storage indicators agree. Its derivation lists the edges above; its gate is the `sys_gw_users` archetype share.

**What the schema surfaces.** Two of the rule's three stress signals observe the stock, and the third observes a block-level ratio. Nothing observes extraction at MWS level, which is why SEFT has to borrow local support from context signals. The schema turns that into a specific community input to add, and a specific mechanism edge (cropping intensity → extraction) to test on panel data.

## SEFT correspondence and changes

The schema is built by extending SEFT's knowledge files, not replacing them. Most elements already exist in SEFT under another name; the changes are mostly added fields, a few renames, and four new files. The same schema covers the watershed files in `knowledge/` and the waterbody files in `knowledge/waterbody/`, with an `entity_type` field telling them apart.

| Schema element | SEFT today | Change in v0.1 | Change type |
| --- | --- | --- | --- |
| Entity type | MWS (`knowledge/`), waterbody (`knowledge/waterbody/`), village (`villages.json`) | add `entity_type` to variables, signals and rules | extend |
| Variable (concept) | `causal_graph.json` nodes: 36, typed driver, pressure, state, outcome (plus `M_social`) | add `kind`; keep D/P/S/O as `role`; split nodes too coarse to type (`S_gw`, groundwater state) into a stock and a condition | extend |
| Indicator | `variables.json`: expression, unit, label, group | becomes the indicator registry, expressions unchanged; add `observes` and `bias` (the CS issue ids now in signal notes) | extend |
| Observation edge | node `indicators` lists; a signal's `var` | each `indicators` entry becomes an `observed_by` record with scale and reliability | extend |
| Dimension | none | new `dimensions.json` with value trees, including actor group | new file |
| Context | `contexts.json` classes; `ctx_*` signals; the `condition` expression on 13 of 87 edges | edge `condition` renamed `applies_in`, same expression syntax; `contexts.json` unchanged | rename |
| System archetype | `archetypes.json` shares, `present_at` | unchanged; `habitats.json` later on the same pattern | keep |
| Condition | observed stresses in `taxonomy.json`; each rule's `node` | observed stresses gain `polarity`; rules gain `asserts`, naming the condition they decide | extend |
| Threshold | `signals.json` `thresholds` (`when`, `value`, `severe`, `sources`), `percentile_fallback` | add `kind` (mechanistic, normative, detection) and `precision` | extend |
| Mechanism edge | `causal_graph.json` edges: `from`, `to`, `sign`, `mechanism`, `confidence`, `condition`, `sources` | add `id`, `kind`, `claim_type`, `spatial`, `shape`, `lag`, optional `magnitude`, `evidence`, `review_state`; `confidence` becomes computed | extend |
| Accumulation, definitional, structural edges | none | expressed through the edge `kind` field | new kinds |
| Instance record | none | instance records, stored with the entity data outside `knowledge/`, referencing knowledge ids | new |
| Intervention | `interventions.json` (side, category, site rules, `suits`, `avoid`, `addresses`, schemes) | add `acts_on` edges | extend |
| Evidence | `sources.json` bibliography; `sources` ids on edges, signals, rules | `sources.json` stays the bibliography; elements gain `evidence` entries (source id, method family, stance, quote, review state) | extend |
| Community input | `questions.json` options with likelihood ratios; `community_vars` in `interventions.json`; `commons_connect.json` | add `informs` (the variable a question supplies); likelihood ratios read as observation reliability | extend |
| Signal | `signals.json` | add `observes` (the observation edge it tests) | extend |
| Rule | `causal_graph.json` `stresses`: trigger, intensity, signals by role, `severe_at`, rationale, public note | add `asserts`, `pathway` (edge ids) and a derivation stamp; flag signals off the pathway as `empirical` | extend |
| Index, scenario, simulation specification | `priority.py`; impact registries | new files as each use case is built | new |
| Assertion | computed results in `data/computed/` (already stamped with a knowledge hash) | record rule version and unknown inputs per assertion | extend |
| Ground-truth label | `config/groundtruth/final_ground_truth.json`: production system → pathway → positive and negative MWS lists | add source type, scope, time window, reliability and review state per label | extend |
| Revision | `config/groundtruth/changes.md` | add a machine-readable `changes.json` beside it: labels cited, effect, sample share, in-sample flag | extend |
| Loop | none | new `loops.json` | new file |
| Knowledge-gap register | none | generated by `validate` | new |

Unchanged: `pools.json` (published percentile pools), `schemes.json`, `notes.json`, the report files, and `sheet_rules.json`, which stays the Signal\_Verification baseline for ground-truth comparison.

**Separate, linked catalogues.** MWS and waterbody concepts stay in separate files, as in SEFT, but are linkable. A link records the SEM relation between the two entity types and how one aggregates into the other (an MWS's surface-water storage is the sum over its waterbodies). Cross-entity edges then carry changes across the link in both directions: falling groundwater in an MWS raises seepage losses from its waterbodies, and percolation from a waterbody recharges its MWS.

### Local transformation of SEFT's causal graph

The split of SEFT's nodes into typed variables is done in a local copy only, in a `kg/` folder beside SEFT's `knowledge/`, without changing any SEFT file. A hand-written `mapping.json` and a script `transform_seft.py` generate the schema files and a `CHANGELOG.md` from SEFT's `causal_graph.json` (version 0.3). That keeps open the choice between upgrading SEFT later and keeping a transformation layer.

|  | SEFT 0.3 | Schema v0.1 (local) |
| --- | --- | --- |
| Nodes or concepts | 36 nodes | 75 concepts: 47 variables and conditions from nodes and splits, 28 rule conditions |
| Edges | 87 | 96 MWS edges (73 mechanism, 18 definitional, 4 accumulation, 1 structural) and 4 waterbody edges |
| Nodes split | — | 9 (for example `S_gw` into groundwater storage and depth; `O_yield` into crop output and crop failure) |
| Edges re-signed | — | 8, all on outcome nodes |
| Edges re-routed to a split node | — | 14 |

The main finding is that SEFT's outcome nodes have no fixed orientation. `O_rabi` is read as rabi cropped area by one edge and as reduced rabi area by another; `O_drinking` and `O_forest_liv` carry signs that fit only their opposites. Fixing each variable's orientation forced eight re-signs, each logged with its reason. The changelog also lists edges flagged as shortcuts into stocks (8), modifiers rather than causes (2), concepts with no edges yet (4), and variables with no indicator (9).

### Conceptual inputs from other projects

The other projects shaped the elements without being mapped field by field:

- **WaterKG:** variable keys, dimensions, operators, canonical edge direction, provisional variables and a quarantine list;
- **Climate RAG:** contexts with parent and child, conditioning variables, and keeping match coverage separate from similarity;
- **CoRE Insights:** evidence cards, missing-variable questions, and agro-ecological region and aquifer typing of evidence;
- **CSO stress taxonomy:** observed and causal conditions, and case studies as labels;
- **Avian-KG:** presence variables with taxon dimensions, and habitats as a later archetype-like element.

Two terms are not carried over: Climate RAG's *Transition* (here an intervention between contexts) and *pattern*, which meant a rule's trigger expression.

## Decisions and open questions

### Decided for v0.1

| Topic | Decision |
| --- | --- |
| Base | SEFT's knowledge files, extended; other projects are conceptual inputs |
| Encoding and registries | Plain JSON in SEFT's `knowledge/`; the variable catalogue and indicator registry live there |
| Catalogues | MWS and waterbody concepts in separate files, linked by SEM relation and aggregation |
| SEFT node splits | Done in a local `kg/` copy by a mapping and a script, with a changelog; upgrading SEFT or keeping a transformation layer is decided later |
| Graph versus instance data | The graph holds types of relationships only. Community statements about named places, labels, assertions and dated observations are instance records, stored with the entity data and linked by id; they become evidence for edges and enrich their contexts |
| Cross-entity mechanisms | Supported; an edge names the SEM relation, so a same-MWS edge and an upstream-to-downstream edge between the same variables can coexist. Modifiers that alter an edge's strength are context effects on that edge, not edges |
| Archetypes | Fixed context; change over time is carried by conditions and transitions; habitats will follow the archetype pattern |
| Conditions | Boolean (holds, does not hold, unknown); intensity belongs to an assertion; stress and opportunity are polarities |
| Distribution | Carried as the actor-group dimension on any stock or flow |
| Magnitudes | A desired form per edge, plus every form a source reports, kept as reported; converted only when the conversion is defined |
| Time | A lag on an edge is a value and a unit (1 month, 1 year, 2 years); calendar years belong to instance data |
| Weights | Confidence cut-offs, reliability weights and context-matching weights are configuration, tuned against ground truth |
| Ground-truth corrections | May land in a derived artefact (signal, rule) or in the graph; the smallest fix that explains the labels is preferred |
| Data use | Community questions and data may be used freely to improve the graph. Answers, statements and labels are JSON instance records that name CoRE Stack entities and time periods (format in kg/instances/README.md) |
| Terms | *Threshold*, not landmark; *pattern* retired |
| Contingent edges | Not supported; joint effects go through a named condition |
| Shortcut edges | Allowed, flagged, expanded through a flow when it is known |
| Loops | A full element; functional types are named loops |
| Complexity | Driven by the use cases; no process equations |
| Imprecision | Minimal records, field precision, review states, reliability weights and a gap register |

### Still open

- [ ] **Desired magnitude forms.** Whether the desired form defaults by variable kind (percent change for flows, absolute change for stocks) or is set edge by edge.
- [ ] **Outcome orientation in SEFT.** Fix the eight re-signed edges in SEFT itself, or keep the correction in the transformation layer?
- [ ] **Initial weights.** Starting values for the confidence cut-offs, reliability weights and context-matching weights before ground-truth tuning.
- [ ] **Habitats.** When to write habitat share rules and link the Avian-KG to the CoRE Stack.
