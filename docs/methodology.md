# Methodology

How the grounded knowledge graph is built from SEFT, how SEFT's signals and rules are checked against it, and how it is used to guide code generation for CoRE Stack questions, including how generated code is checked and repaired. The two detailed notes from the code-generation tab, *How the reference code was written* and *Methodology of the LLM loop*, follow at the end.

**Documents.** [Research area document v1.1 (PDF)](https://github.com/aaditeshwar/grounded-knowledge-graphs/blob/main/docs/research-area-v1.1.pdf) · [Canonical schema v0.1 (PDF)](https://github.com/aaditeshwar/grounded-knowledge-graphs/blob/main/docs/schema-v0.1.pdf) · [Repository](https://github.com/aaditeshwar/grounded-knowledge-graphs) · [Repository zip](https://github.com/aaditeshwar/grounded-knowledge-graphs/archive/refs/heads/main.zip) · [CHANGELOG.md](https://github.com/aaditeshwar/grounded-knowledge-graphs/blob/main/grounded-kg/CHANGELOG.md) · [SEFT atlas](https://act4d.iitd.ac.in/seft/web/index.html)

## 1. The pipeline at a glance

| Step | Input | Output | Code |
| --- | --- | --- | --- |
| 1. Transform | SEFT's causal graph (36 nodes, 87 edges), variables, ground truth | The grounded KG: 75 concepts, 157 edges, an indicator registry, MWS–waterbody links, a changelog | `code/seft_to_grounded_kg/transform_seft.py` + hand-written `mapping.json` |
| 2. Derive | SEFT's 113 MWS signals, 28 MWS rules, 11 waterbody rules, contexts, archetypes | The same rules and signals, each with a derivation that links it back to the KG, a sign check, gaps and a grounding status | `code/seft_rules_to_derived/derive_rules.py` |
| 3. Query | The KG and the derived rules | Answers to nine kinds of question (causes, outcomes, paths, confounders, measurement, conditions, contexts) | `examples/kglens.py`, `examples/kgquery.py` |
| 4. Reference code | A question, the KG, CoRE Stack data | Hand-written, KG-guided Polars code with each step tied to KG ids | `examples/<id>/kg_guided.py` or `reference.py` |
| 5. LLM loop | A question | Routing; code without and with KG guidance; checks and repairs; outputs on real data; two answers; their comparison | `examples/llm/kg_assist.py`, `codecheck.py`, `compare_answers.py` |

The graph holds only types of relationships (concepts, edges, contexts, evidence). Everything about named places and periods (labels, answers, statements) lives in instance records outside it and points to it by id. SEFT's files are read, never changed.

## 2. From SEFT to the grounded KG

SEFT's causal graph uses driver, pressure, state and outcome nodes. Several of them are too coarse to compute with: a node like `S_gw` (groundwater state) mixes a stock (storage) with a reading of it (depth), and outcome nodes carry no fixed direction. The transformation rewrites SEFT's graph into the canonical schema without touching SEFT.

**What `mapping.json` says (by hand).** New concepts with their kind (stock, flow, ratio, event, static context, condition) and orientation; each SEFT node's default target concept; per-edge overrides (re-route to a split node, re-sign, change the kind); edges to add; SEFT edges that are really context effects (a factor that changes how strongly an edge acts, not a cause); waterbody concepts and their links to MWS concepts; and the update log that heads the changelog.

**What `transform_seft.py` does (mechanically).**

1. Reads `causal_graph.json`, `variables.json` and `waterbody/variables.json` from a SEFT checkout (waterbody-atlas branch, commit `a77407d`).
2. Maps each node to its concept, applies the overrides, and gives every edge an id, a kind (mechanism, definitional, accumulation, structural), a relation string read from the kinds of its two ends, `applies_in` (SEFT's edge condition, same expression syntax), `context_effects`, `spatial`, `lag`, `magnitude`, `evidence` and `review_state`.
3. Turns each node's indicator list into observation edges from the concept to the indicator registry (`indicators.json`), with scale and known biases.
4. Converts SEFT's ground-truth labels into instance records (`entity-data/labels_seft_groundtruth.json`).
5. **Stops with a list of errors** if a SEFT node or edge has no mapping, an override matches nothing, or an accumulation edge does not run from a flow to a stock. When SEFT changes, `mapping.json` is extended and the script re-run.
6. Writes a changelog: every split, re-sign, re-route, added edge and flag, each with its reason.

**What came out.** 9 nodes split (for example `S_gw` into groundwater storage and groundwater depth; `O_yield` into crop output and crop failure), 14 edges re-routed to a split node, 8 edges re-signed. The main finding: SEFT's outcome nodes have no fixed orientation. `O_rabi` is read as rabi cropped area by one edge and as reduced rabi area by another, so fixing each variable's orientation forced the re-signs. The changelog also flags 8 shortcuts into stocks, 2 modifiers drawn as causes, 4 concepts with no edges, and 9 variables with no indicator.

| | SEFT 0.3 | Grounded KG (schema v0.1) |
| --- | --- | --- |
| Nodes / concepts | 36 | 75 (47 variables and conditions from nodes and splits, 28 rule conditions) |
| Edges | 87 | 157: 71 mechanism, 18 definitional, 4 accumulation, 1 structural, 63 observation |

## 3. Signals and rules, checked for groundedness

SEFT diagnoses stresses and opportunities with rules over signals (thresholded indicators). The derivation keeps every threshold, trigger and intensity unchanged, so each derived rule asserts exactly what SEFT's rule asserts; what it adds is the link back to the graph, so that a rule can be explained, questioned and revised through the KG.

**Tracing a rule.** Each rule asserts one condition concept. Each of its evidence signals is traced:

1. from the signal's indicator, through an observation edge, to the concept it observes (and what "on" means for it: high or low);
2. from that concept to the condition along the shortest causal path. The concept can be an observed **cause** (path from it to the condition), an observed **effect** (path from the condition to it), or share a nearby common driver with it (**shared cause**, at most three edges in all);
3. the product of the edge signs along the path is compared with the signal's direction: a signal that fires when its concept is high must push the condition towards holding.

Context signals are matched to the edges' `applies_in` and `context_effects`; system signals to archetypes.

**Grounding status.** *Grounded*: every evidence signal reaches the condition with an agreeing sign and every context is in the KG. *Partly grounded*: at least one agreeing link. *Ungrounded*: none. *No condition in KG*: the rule's condition is not yet a concept.

**Results.** Of SEFT's 28 MWS rules, 5 are grounded, 15 partly grounded and 8 ungrounded. Of 82 evidence links, 45 agree in sign, 1 disagrees, 29 end at no concept, 5 find no path and 2 are unresolved; 39 of 113 signals use an indicator no concept observes. All 11 waterbody rules have no condition concept yet. Each gap is listed (`derived/REPORT.md`): the fix may belong in the KG (a missing edge, context or observation) or in the rule (a signal used against the KG's sign). The report does not decide which; that is the knowledge-gap register the research area starts from.

The *Rules and signals* tab shows each rule traced into the graph.

## 4. Querying the KG

`kglens.py` reads the graph and the derived rules; `kgquery.py` answers nine kinds of question, each returning a short note with ids, signs, contexts and indicators:

| Query | Answers |
| --- | --- |
| `find_concepts` | which concepts a phrase refers to |
| `enumerate_causes` / `enumerate_outcomes` | what drives a concept or what it leads to, with signs, mechanisms and contexts, up to four hops |
| `explain_link` | all causal paths between two concepts and the expected sign of each |
| `find_confounders` | other causes of the target, so code can control or stratify for them |
| `how_to_measure` | the indicators that observe a concept, with expression, unit, scale and bias, or the nearest proxies |
| `list_conditions` / `describe_condition` | the diagnostic conditions about a concept and how each is computed |
| `describe_contexts` | context classes (aquifer, canal, rainfall, terrain, groundwater category, cropping) as expressions over indicators |

`compose_clarification` joins the notes into one *KG clarification*, appends every indicator expression and context definition it mentions, and trims it to a share of the model's context window.

## 5. Reference code

For each example question a reference script was written by hand with the KG open: the KG decides what to compute (which concept, which indicator, which contexts to stratify by, which confounders to hold fixed, what sign to expect) and each step is marked with the KG ids it relies on, so the browser can light them up. Data-only examples have a `reference.py` that uses no KG; KG-only examples have a reference that prints the KG's own note. The full note follows below (*How the reference code was written*).

## 6. The LLM loop

`kg_assist.py` runs the same steps for every question, once without and once with the KG, so the two can be compared:

1. **Route.** One call decides the kind of question: *KG only* (how or why things work, no numbers for a place), *data only* (values, lists, rankings for a place), *KG + data* (causes, effects, impacts, relationships in a place), or *out of scope*. It also lists the places named (subject or example). The prompt is generated from the KG and the data schema. Deterministic rules then apply: a place must be named in the question; generic words (upstream micro-watersheds, semi-arid areas) are not places; a data-only question without a place asks for one; a KG + data question without a place is answered from the KG with a request for a place; an out-of-scope call is overturned when a missing place has a context profile or the question names a KG concept.
2. **Resolve places.** A cached tehsil, district or state is used as it is; a basin expands to its cached districts; another place gets a **stand-in**: the cached district whose micro-watersheds best match its contexts (rainfall, aquifer, terrain, from `support/places.json` or the question), with the match score reported.
3. **Plan and query the KG** (with-KG path only). The model plans up to five KGLens queries; their notes become the KG clarification.
4. **Declare.** Before writing code, the model declares the tables (place, grain, conditions), up to fifteen columns (constrained to the schema's names), filters, what is not in the data, and a plan of up to five steps (quantity, columns, operation, grouping). The declaration is checked: unknown columns get alternatives, the grain is inferred, and a step that would be flat (a whole-period column broken down by year) is flagged.
5. **Write code.** Same system prompt, data documentation, declaration and question for both paths; the with-KG path adds the clarification. Prompts are assembled within a token budget (sections shrink in a fixed order).
6. **Check, repair, run** (section 7).
7. **Answer.** Each path's answer is written from its own printed output, the column units and definitions, and which places were stand-ins; the with-KG answer must tie each finding to a KG link by id and say what the output cannot test.
8. **Reference and comparison.** The reference script runs; the two answers are compared (section 8).

## 7. Code checks and repair

Small local models (qwen2.5:14b) write code that often fails: old Polars names, columns that do not exist, the wrong table grain, invented methods. The loop's aim is that **neither path ends with a code error**, so that the comparison is about reasoning rather than about which path crashed. Both paths get the same checks and the same help; only the KG clarification differs.

### 7.1 Static checks (before running)

`codecheck.static_check` parses the script and checks, without running it:

| Check | Example it catches |
| --- | --- |
| Undefined names; module attributes | `np` used without import; `pl.col_` |
| Methods on Polars types, by introspection of the installed Polars | `Expr.rolling_slope`, `Expr.group_by`, `DataFrame.to_list` |
| Call signatures of coredata and Polars functions | `pl.corr(..., min_n=3)`, `rolling_map(..., by=...)` |
| Column names per grain, allowing names the script creates | `dg_trend` read from a year table; `mean_dg_trend` never created |
| Condition columns read from a table loaded without `conditions=True` | `groundwater.over_extraction__holds` |
| Places passed to `cd.table` against the question's places | `cd.table('Godda district')` for a Krishna question |
| `cd.need` on names the script creates later | `cd.need(df, 'mean_dg_trend')` |
| String literals in `then()` / `otherwise()` read as column names | `pl.when(...).then('high')` |
| `.dt` / `.str` on the wrong dtype | `.str.contains` on a number |
| **Flat results**: a per-year or per-season result computed only from whole-period columns, which repeat in every row | `dg_share` grouped by season; a 2022-only mean of `dg_mean` |

### 7.2 Dry run and error reading

The script then runs on real data in a subprocess with a timeout. A traceback is parsed into the failing line and an issue with **suggestions**, drawn from:

- **the data schema**: close column names, the grain a column lives on, and the columns that vary on a grain (taken from a column's definition: `dg_mean = mean(hydro.delta_g)` points to `hydro.delta_g` by year and `hseas.delta_g` by season);
- **a table of Polars renames** (`polars_renames.json`): old names and their current form (`with_column` → `with_columns`, `shift_and_fill` → `shift`, `groupby` → `group_by`);
- **introspection and docstrings** of the installed Polars: which type has the method, and the docstring's own example;
- **targeted hints** for recurring mistakes: a DataFrame inside an expression (use `.item()` or a join), a column dropped by an aggregation (the frame holds only the aggregated columns), an id-like name (`entity` → `mws_id`), `.item()` on a plain number, a property called like a method (`df.schema()`), List vs Array dtypes.

A script that ran is checked again for **empty tables** (a filter that matched nothing) and the static **flat-result** check.

Every issue is put in one of five categories, so failures can be counted: place/API, grain, column, Python/Polars, result.

### 7.3 Deterministic fixes (`autofix`)

Before every check, fixes that need no model are applied and logged, repeated until nothing changes (one fix can reveal the next):

- Polars renames from the table;
- text in `then()` / `otherwise()` wrapped in `pl.lit()`;
- a table moved to the coarsest grain that has the columns read from it, found by tracing the variable back to its `cd.table` call (also through `cd.need` and `cd.corr` arguments);
- `conditions=True` added to a table whose condition columns are read;
- names the script creates removed from `cd.need`;
- Series methods on a one-column DataFrame routed through `.to_series()`;
- `pl.count()` with no column → `pl.len()`;
- `DataFrame.collect()` removed; `.schema()`, `.columns()`, `.shape()` → properties; `printSchema()` → `print(df.schema)`.

### 7.4 The repair loop

```
round 0: autofix → check → run
for each further round (up to --repair-rounds, default 2):
    if no issues: stop
    if the same issue came back, or the repairs are used up: REWRITE from the code prompt,
        listing every problem so far to avoid
    else: REPAIR with the issues, their suggestions, the data API brief, the places,
        the declared columns and the history of earlier rounds
    autofix → check → run
the rewrite gets one repair of its own
if a later round broke a script that had run: keep the version that ran
```

- A script that ran is repaired only for a place issue, an empty table or a flat result; otherwise it is kept.
- A grain issue also updates the declaration's tables, so the next prompt carries the right grain.
- Every round is logged with its issues, categories, autofixes, exit code and what came next (`repair`, `regenerate`, `kept`); the browser shows them round by round.
- Calls have timeouts (route, declaration, code) and a token cap on code, so a stuck model cannot stall a run; a timed-out stage is logged and skipped where it can be.

### 7.5 What the runs taught

The checks grew from the failures of logged runs (qwen2.5:14b, 16k context, December 2026). In the first runs, old Polars names and string literals survived every repair round even when the suggestion named the fix, which is why fixes that need no model came first. Later runs showed subtler failures: tables at the wrong grain, columns that repeat in every year row and give flat answers reported as findings, and an aggregation that drops the column the next line reads. In the 27-question run on act4d (8 December), every script ran except two with-KG scripts, each failing on a pattern now fixed automatically (a place given as `('Nashik', 'district')`; LazyFrame habits on an eager DataFrame). On most questions the without-KG script needed more repair rounds than the with-KG script (for example 6 against 2 on P5, 4 against 1 on E5); P6 and O2 went the other way.

## 8. Comparing the two answers

`compare_answers.py` runs as the last step of every question and logs, per answer:

- **measured**: whether its script ran; the share of its numbers found in its own printed output (or, for KG-only answers, in the KG note); flat year or season tables; KG ids cited and how many are in the note; whether it says what the data cannot show and that a stand-in was used; column overlap with the reference script;
- **judged** (optional): a model scores both answers blind, in shuffled A/B order, 1–5 on grounding, logic, coverage and limits, given both outputs, the KG note for the with-KG answer and the reference output, and says which is stronger and why.

The *Contrast* tab shows both, in the code-generation tab and in live chat. A judge from the same model family is biased towards its own style; a different judge model is better when one is available. Number grounding alone does not separate the two paths: the differences are in choosing the right measures, contexts and limits.

## 9. Limits

The KG is schema v0.1 from one source (SEFT); 9 variables have no indicator and many rule links are ungrounded. Stand-ins match places by context shares, an assumption the answers must state. The judge is a model. The CoRE Stack's modelled storage change is biased negative and is used only through pooled percentiles or relative comparisons.
