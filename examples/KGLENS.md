# kglens: how the examples use the grounded KG

`kglens.py` is a small Python module that sits between CoRE Lens and the grounded KG. CoRE Lens gives the data and the statistics. kglens decides, from the KG, where to start in the graph, which parts of the data to use, in which contexts to test them, and what result to expect. It also records every KG element the run relied on.

It reads the KG and never writes to it.

```
 query text ──▶ suggest ──▶ seed ids (written out in code) ──▶ neighbourhood / upstream / downstream ──▶ Subgraph
                                                                    │ indicators(), context_dims(), rules(), gaps()
   CoRE Lens                         kglens                         ▼
 AoI(...).mws ──df──▶ indicator_table (indicator registry) ──▶ one row per MWS
 .static / .annual    add_contexts    (context registry)   ──▶ + ctx_aquifer, ctx_canal ...
                      evaluate_rule   (derived rules)      ──▶ + <rule>__holds, __intensity
                      as_result ──▶ CoRE Lens Result ──▶ .stats.correlate / test / similarity / change / anomaly
                      check_sign, caveats                  ──▶ does the data agree with the KG's sign?
                      report()                             ──▶ table of every KG element used
```

The examples' use of CoRE Lens, and what is still missing from it, is listed in [CORE_LENS_ISSUES.md](CORE_LENS_ISSUES.md).

## 1. Loading

```python
from kglens import KG
kg = KG()               # verbose=True prints a line for every KG element used
```

`KG()` loads these files from the repository:

| Attribute | Source | What it holds |
|---|---|---|
| `kg.concepts` | `grounded-kg/concepts.json`, `grounded-kg/waterbody/concepts.json` | 75 MWS and 3 waterbody concepts, each with aliases |
| `kg.edges` | `grounded-kg/edges.json`, `grounded-kg/waterbody/edges.json` | mechanism, observation, definitional, accumulation and structural edges |
| `kg.indicators` | `grounded-kg/indicators.json` | 171 indicators, each an expression over CoRE Stack fields |
| `kg.rules`, `kg.signals` | `derived/rules.json`, `derived/signals.json` | SEFT's rules and signals, with their derivations back to the KG |
| `kg.fields` | `examples/columns.json` | each CoRE Stack field mapped to candidate CoRE Lens column names (unconfirmed) |
| `kg.contexts` | `examples/support/contexts.json` | SEFT's context classes (aquifer, rainfall, terrain, canal, groundwater category, cropping) |

## 2. Citing: the trace

Each call that relies on the KG goes through `kg.cite()`. That call records the element and prints one line:

```
[KG] e003: Monsoon variability --(-)--> Groundwater recharge [mechanism]; ctx.aquifer == 'hard_rock'  <- candidate cause of well failure
```

Other line prefixes:

| Prefix | Meaning |
|---|---|
| `[KG suggest]` | candidate entry points; nothing is cited |
| `[KG traverse]` | a traversed subgraph (`sg.show()`) |
| `[KG gap]` | something the KG cannot do |
| `[KG check]` | a sign check |
| `[KG caveat]` | a known bias recorded on an observation edge |
| `[data]` | a column that could not be found |
| `[CoRE Lens]` | a CoRE Lens limitation the script worked around |

`kg.report()` returns all cited elements as a Polars DataFrame, in order of first use.

The lookups that cite are `kg.concept(id, why)`, `kg.edge(id, why)`, `kg.rule(id, why)` and `kg.cite(id, why, kind)`. `kind` resolves ids that are both a rule and a concept.

## 3. Entry points: `suggest`

```python
matches = kg.suggest("wells dried up early despite normal rainfall", k=5)
# [KG suggest] ... -> well_failure (concept, 1.00: id 'well failure'; label 'Well failure'), rainfall (concept, 0.39: ...), ...
SEED = "well_failure"          # chosen, and written out, so the trace can be checked
```

`suggest(text, k=5, kinds=("concept", "rule", "indicator", "edge"), entity_type=None, scorer=None)` returns `Match` objects, best first. Each `Match` has:

- `id`, `kind`, `label`;
- `score`, scaled so the best match is 1.0;
- `matched`: which field matched and on what, for example `alias 'wells dried'`;
- `concepts`: the concepts the match leads to. For a concept this is itself. For a rule, the concept it asserts. For an indicator, the concepts it observes. For an edge, both ends.

What the default `KeywordScorer` searches:

| Kind | Fields searched (weight) |
|---|---|
| concept | aliases (3), label (2.5), id (1.5), description (1) |
| rule | label (2.5), interpretation (1) |
| indicator | label (2.5), id (1.5) |
| edge | the two concept labels and the relation (2.5), mechanism text (1) |

Matching works like this:

- **Words.** Words are lower-cased and lightly stemmed (`wells` → `well`). Common question words are dropped.
- **Rarity.** Each matched word is weighted by its rarity (idf).
- **Phrases.** An alias or label that appears whole in the query counts double.

Aliases come from the concept records. The `aliases` field was added to schema v0.1; the aliases are hand-authored in `code/seft_to_grounded_kg/aliases.json`. Most of the time, matching is only as good as the aliases.

**Why the examples still write ids out.** `suggest` is a proposal, not a decision. It can rank a near miss first: "groundwater situation" ranks *saline groundwater* above *over-extraction*, and "hydrological health" maps to *multi-sector vulnerability*, which is broader than water. Every example therefore calls `suggest` and then writes the chosen ids explicitly, with a comment saying so. A reader can then check the trace against the query, and the run does not change silently when aliases change.

**Other scorers.** Any object with `score(query, docs) -> list[Match]` can be passed as `scorer=`. An embedding scorer, or a hybrid of keyword and embedding scores, can replace the keyword one without changing any caller. Graph RAG builds on the same pieces: `suggest` gives seeds, `neighbourhood` expands them, and the subgraph (`sg.table()`, `sg.indicators()`, `sg.rules()`) is written into the code-generation prompt.

## 4. Traversal: `neighbourhood` and `Subgraph`

```python
causes = kg.upstream("well_failure", hops=3)                 # = kg.neighbourhood(..., direction="up")
causes.show()                                                # prints the edges hop by hop
causes.cite("candidate cause of well failure")              # records them in the trace
causes.indicator_ids()   # indicators of every concept in the subgraph
causes.context_dims()    # ['aquifer', 'canal']: the contexts its edges depend on
causes.gaps()            # concepts in the subgraph that no indicator observes
```

`kg.neighbourhood(seeds, direction="up"|"down"|"both", hops=2, ...)` walks breadth-first from one or more seed concepts. Upstream follows edges into a node (its causes); downstream follows edges out of it (its effects). Observation edges are not walked. They are reached with `sg.indicators()`.

Filters:

| Argument | Effect |
|---|---|
| `edge_kinds` | which edge kinds to follow; default mechanism, accumulation, definitional, structural |
| `signs` | keep only edges with these signs (`'+'`, `'-'`, `'unclear'`) |
| `context` | e.g. `{"aquifer": "hard_rock", "canal": "no_canal"}`. An edge whose `applies_in` contradicts it is dropped. One that cannot be decided from it is kept and marked `conditional`, or dropped if `keep_conditional=False`. |
| `exclude_flags` | drop edges with these flags (`shortcut`, `resigned`, `added`, `shortcut_expanded`) |
| `min_confidence` | `'low'` < `'medium'` < `'high'` (SEFT's confidence); edges without one are kept |
| `entity_type` | stay on `'mws'` or on `'waterbody'` concepts |
| `stop_at_kinds` | reach concepts of these kinds but do not expand past them, e.g. `{"static_context"}` |
| `node_filter` | any other test on a concept record |

Edges that a filter removed are listed in `sg.dropped`, with the reason.

A `Subgraph` has:

| Member | Returns |
|---|---|
| `nodes`, `edges` | dicts. Nodes carry `hop` and `dir`; edges carry `hop`, `dir`, `conditional` and their context effects |
| `node_ids(kind=, hop=)`, `edge_ids(conditional=)` | filtered id lists |
| `paths(to=None)` | paths inside the subgraph to a seed (upstream) or from a seed (downstream), as lists of edges; sign them with `KG.path_sign` |
| `indicators(nodes=None)`, `indicator_ids()` | observation edges of the subgraph's concepts: concept, edge, indicator, sign, scale |
| `gaps()` | concepts with no indicator |
| `rules()` | derived rules that assert, or are derived through, a concept in the subgraph |
| `context_dims()` | context dimensions its edges depend on, ready for `kg.add_contexts` |
| `cite(why, edges=True, nodes=False, observation=False)` | records elements in the trace |
| `table()`, `show()` | a Polars table of the edges; a printout |

Shortcuts:

| Call | Returns |
|---|---|
| `kg.upstream(c, hops, **filters)`, `kg.downstream(c, hops, **filters)` | `neighbourhood` in one direction |
| `kg.drivers_of(c, hops=4)` | upstream concepts that nothing in the traversed graph causes (root causes) |
| `kg.effects_of(c, hops=4)` | downstream concepts that cause nothing further in the traversed graph (end effects) |
| `kg.measurable(c, hops=2)` | the nearest concepts that have an indicator, with their observation edges, nearest first |
| `kg.rules_about(c)` | derived rules that assert `c` or use it in their derivation |
| `kg.paths(src, dst, max_hops=4)` | all simple causal paths between two concepts over the whole KG |

**Lower-level calls.** These cite every edge they return. They are kept for one-hop lookups.

| Call | Returns |
|---|---|
| `kg.into(c)` | causal edges into concept `c` |
| `kg.out_of(c)` | causal edges out of `c` |
| `kg.observed_by(c)` | observation edges from `c` to its indicators; prints a gap if there are none |

**Traversal does not cite; the code cites what it uses.** A traversal finds candidates, and the code then cites what it relies on, either with `sg.cite()` or with `kg.edge()` on the edges it picks. The examples also check their explicit choices against the traversal, for example `assert {"e003", "e006", "e009"} <= set(causes.edges)`. If the KG changes so that a chosen edge is no longer on the path, the run stops instead of citing a stale reason.

## 4a. A query interface for LLMs: `kgquery.ask`

The calls above are for code that already knows what it wants. When an LLM sits between the user and the KG, it needs fewer, named queries with forgiving parameters, and answers it can read. `kgquery.py` gives it that:

```python
from kgquery import ask, compose_clarification
a = ask(kg, {"type": "enumerate_causes", "params": {"concept": "wells drying up", "context": "hard rock, no canal", "hops": 3}})
a.note          # Markdown: causes hop by hop, with signs, mechanisms, contexts, net sign per cause, what cannot be measured
a.edges         # the subgraph as JSON-ready records; also a.concepts, a.indicators, a.rules, a.contexts, a.gaps
a.resolved      # {'concept': {'input': 'wells drying up', 'id': 'well_failure', 'how': "matched concept ... on alias 'wells drying up'"}}
```

There are nine queries: `find_concepts`, `enumerate_causes`, `enumerate_outcomes`, `explain_link`, `find_confounders`, `how_to_measure`, `list_conditions`, `describe_condition` and `describe_contexts`. The interface was designed with these choices:

- **Phrases or ids.** The LLM does not need the KG's ids. Phrases are matched through labels and aliases, and the answer says what each phrase was read as and what the alternatives were. That lets a reader, or a second LLM call, catch a wrong match.
- **Notes bound to the data.** Each answer has a note an LLM can read without the KG. Every name a note gives as data is looked up in core-seft's schema (`kgquery.Binding`, from `coredata.schema()`): an indicator is named as its column, as a column of the year or season grain, or as "not in the data"; a context is its `ctx_*` column with the values present in the cache; a condition is its `<rule>__holds` / `__intensity` columns. Raw source fields (`canal.n`, `soge.class_name`) are never shown as names; definitions are shown only when every name in them is a column. `compose_clarification()` ends with where each name lives (which grain to load).
- **The KG says what not to do.** Notes say which concepts have no indicator, which edges hold only in some contexts ("test them only in micro-watersheds of that class"), which signs are unclear ("evidence, not a test"), and that accumulation edges compare a flow with a stock's trend.
- **Sized for small models.** `catalog_text()` and `vocabulary_text()` give the query catalogue and a trimmed concept list with aliases, about 2.4k tokens together. Planners with less context can name query types only, and `heuristic_params()` fills the parameters by string matching.

`llm/kg_assist.py` runs the whole loop with an LLM and logs it; see [llm/README.md](llm/README.md).

## 5. From CoRE Lens data to KG indicators

```python
aoi    = AoI(data, **kg.scope_kwargs(basin="Krishna"))   # basin -> basin_name, etc.
annual = aoi.mws.between("2015-01-01", "2021-12-31").annual
table  = kg.indicator_table(annual.df(), aoi.mws.static.df(), ["precip_mean", "dg_mean", "aquifer_class"])
```

`indicator_table` joins the annual and static frames and groups them by `mws_id`. Each indicator becomes one column, computed from its expression in the indicator registry. Expressions use SEFT's language and are compiled to Polars by `_Compiler`:

| In the expression | Compiled to |
|---|---|
| `hydro.delta_g` (a CoRE Stack field) | the column found through `columns.json`; `KGColumnError` if none of the candidates exists |
| `mean sum min max std cv count frac` | aggregation over each MWS's years |
| `slope(x)` | OLS slope of `x` on year |
| `late(x, k)`, `early(x, k)`, `first`, `last` | mean of the last or first `k` years, or the first or last value |
| `div(a, b, default)`, `nz(x)`, `abs(x)` | division that is safe at 0, null to 0, absolute value |
| `a if cond else b`, `and/or/not`, comparisons, `+ - * /` | `pl.when`, boolean and arithmetic expressions |

Missing indicators become null columns and are reported.

**Bridge to CoRE Lens.**

| Call | What it does |
|---|---|
| `kg.base_field(ind)` | the CoRE Stack field an indicator summarises, when it is one aggregation of one field: `mean(hydro.et)` → `hydro.et`. Otherwise `None`. |
| `kg.column(ind_or_field, result)` | the CoRE Lens column for that field, for calls such as `annual.stats.anomaly(kg.column("dg_mean", annual), ...)` |
| `kg.as_result(table, like)` | wraps a per-MWS table as a CoRE Lens `Result`, so its `stats` namespace runs on KG indicators and contexts, e.g. `kg.as_result(t, annual).stats.correlate([x, y], group_by="ctx_canal")`. Uses `Result`'s constructor (CORE_LENS_ISSUES.md, I1). |

What the examples use CoRE Lens for:

| Example | CoRE Lens call | KG decision it serves |
|---|---|---|
| O5 | `annual.stats.anomaly(mode="timeseries", method=MAD)` | each cause's field scored for 2021 against the MWS's own baseline |
| O5, O1 | `stats.correlate(...)`, with `group_by=ctx_*` in O1 | sign checks, per context class where an edge applies |
| E3 | `stats.correlate(group_by="stratum")`, `stats.change(method=TREND)` | e027 estimated per aquifer and canal stratum; change over the decade |
| O4, O2 | `stats.change(method=TREND)` | storage trend as a tie-breaker and a briefing line |
| O4, E2, O3 | `stats.test(groups=...)`, `stats.test(periods=...)` | picks against the rest; drought-prone against other MWS within each aquifer class; basins and periods |
| P5 | `sub_annual.aggregate(by="season_year")` | seasonal rainfall minus ET, the measured side of e045 |
| E2 | `annual.aggregate(...)` | per-MWS water-balance terms |
| E5 | `stats.similarity(method=EUCLIDEAN, top_n=3)` | ranking within the context stratum the KG says must match |

## 6. Contexts

```python
dims  = causes.context_dims()                       # or a fixed tuple
table = kg.add_contexts(table, dims=dims)           # adds ctx_aquifer, ctx_canal, ...
```

The classes come from the context registry; the first class whose condition holds wins. A dimension is skipped, with a `[data]` note, if its inputs (`kg.context_inputs(dims)`) are not in the table. Edges hold only in some places (`e003` in hard rock, `e006` where there is no canal), so the examples test an edge only in rows whose context matches the edge's `applies_in`.

## 7. Signals and rules

```python
inds, dims = kg.inputs_for("groundwater.over_extraction")
table = kg.add_contexts(kg.indicator_table(annual.df(), static, inds), dims)
table = kg.evaluate_rule(table, "groundwater.over_extraction")   # adds __holds and __intensity
print(kg.explain("groundwater.over_extraction", ["s_gw_deficit"]))
```

`grade_signal` grades a signal the way SEFT does:

- 0 below the threshold.
- 0.5 at the threshold, rising to 1 at the severe threshold.
- Thresholds can depend on context.
- If there is no absolute threshold, percentiles of the area are used.

`evaluate_rule` compiles the rule's trigger and intensity (`ntrue`, `nknown`, `avg`, `max`, `min`, `<signal>_g`). A missing signal becomes null and is reported. The system gate (archetype shares) is skipped with a gap line, because archetypes are not yet in the KG (CORE_LENS_ISSUES.md, I12).

`explain` turns the rule's derivation into sentences: the concept each signal observes, and its path to the asserted condition.

## 8. Checks

| Call | What it does |
|---|---|
| `kg.check_sign(observed, edges)` | compares an observed association with the sign the KG expects along an edge or path. Returns `agrees with the KG`, `disagrees with the KG`, or `KG sign unclear` when an edge has sign `unclear` (then the result is evidence about the edge, not a test of it) |
| `kg.caveats(*observation_edge_ids)` | prints the scale mismatch and known bias recorded on each observation edge |

## 9. What kglens does not do yet

- **No significance in sign checks.** `check_sign` compares signs only, so a correlation of 0.01 "agrees". It should take the p-value CoRE Lens returns and report "no evidence" below a threshold.
- **No expressions for CoRE Lens.** `indicator_table` computes in Polars on DataFrames. Once CoRE Lens can join static attributes onto annual results (I2), the compiler should emit expressions for `aggregate` and `derive` instead.
- **No search beyond keywords.** There is no embedding or graph-RAG scorer yet, only the interface for one.
- **No spatial traversal.** There is no step across neighbouring micro-watersheds, because every edge is `same_entity` (I13).
- **No changes to the KG.** There is no write-back to `grounded-kg/`, `derived/` or `entity-data/`.
- **No confirmed column names** (`columns.json`, I9).

## 10. Testing

```sh
bash examples/tests/run_all.sh                            # KGLens query test, code-check test and all 9 kg_guided.py on the core-seft cache
python examples/build_index.py                            # examples/index.json for the browser; checks KG ids and step markers
```

Running on the cache shows that the code runs on real numbers. It says nothing about whether the answers are right.
