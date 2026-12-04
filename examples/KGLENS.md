# kglens: how the examples use the grounded KG

`kglens.py` is a small Python module that sits between CoRE Lens and the grounded KG. CoRE Lens gives the data. kglens decides, from the KG, which parts of that data to use, how to combine them and what result to expect. It also leaves a written trace of every KG element the run relied on.

It reads the KG and never writes to it.

```
   CoRE Lens                         kglens                                  your script
 ─────────────            ───────────────────────────────            ─────────────────────────
 AoI(...).mws      ──df──▶ indicator_table   (indicator registry)  ──▶ one row per MWS
 .static / .annual         add_contexts      (context registry)    ──▶ + ctx_aquifer, ctx_canal ...
                           evaluate_rule     (derived rules)       ──▶ + <rule>__holds, __intensity
                           into / out_of / paths / check_sign      ──▶ which causes, which sign
                           report()                                ──▶ table of every KG element used
```

## 1. Loading

```python
from kglens import KG
kg = KG()               # verbose=True prints a line for every KG element used
```

`KG()` loads these files from the repository:

| Attribute | Source | What it holds |
|---|---|---|
| `kg.concepts` | `grounded-kg/concepts.json`, `grounded-kg/waterbody/concepts.json` | 75 MWS and 3 waterbody concepts |
| `kg.edges` | `grounded-kg/edges.json`, `grounded-kg/waterbody/edges.json` | mechanism, observation, definitional, accumulation and structural edges |
| `kg.indicators` | `grounded-kg/indicators.json` | 171 indicators, each an expression over CoRE Stack fields |
| `kg.rules`, `kg.signals` | `derived/rules.json`, `derived/signals.json` | SEFT's rules and signals, with their derivations back to the KG |
| `kg.fields` | `examples/columns.json` | each CoRE Stack field mapped to candidate CoRE Lens column names |
| `kg.contexts` | `examples/support/contexts.json` | SEFT's context classes (aquifer, rainfall, terrain, canal, groundwater category, cropping) |

## 2. Citing: the trace

Each call that relies on the KG goes through `kg.cite()`. That call records the element and prints one line:

```
[KG] e003: Monsoon variability --(-)--> Groundwater recharge [mechanism]; ctx.aquifer == 'hard_rock'  <- H1: how the rain fell
```

Other line prefixes:

- `[KG gap]`: the KG cannot do what was asked, for example a concept with no indicator, or a signal whose inputs are missing.
- `[KG check]`: a sign check.
- `[KG caveat]`: a known bias recorded on an observation edge.
- `[data]`: a CoRE Lens column that could not be found.

`kg.report()` returns all cited elements as a Polars DataFrame, in order of first use. The browser's Code generation tab shows the same links, read from each example's `example.json`.

The lookups that cite are:

| Call | Returns |
|---|---|
| `kg.concept(id, why)` | the concept record |
| `kg.edge(id, why)` | the edge record |
| `kg.rule(id, why)` | the derived rule |
| `kg.cite(id, why, kind)` | any of the above; `kind` resolves ids that are both a rule and a concept |

## 3. Walking the graph

These calls cite every edge they return:

| Call | Returns |
|---|---|
| `kg.into(c)` | causal edges into concept `c` (observation edges excluded) |
| `kg.out_of(c)` | causal edges out of `c` |
| `kg.observed_by(c)` | observation edges from `c` to its indicators; prints a gap if there are none |

These calls do not cite anything:

| Call | Returns |
|---|---|
| `kg.paths(src, dst, max_hops=4)` | all simple causal paths from `src` to `dst`, as lists of edges |
| `KG.path_sign(edges)` | the product of the edge signs: +1, −1, or 0 if any sign is unclear |
| `KG.contexts_of(edge)` | the edge's `applies_in` condition and its context-effect conditions |

These are one-hop calls with no filters. Section 8 lists what is missing.

## 4. From CoRE Lens data to KG indicators

```python
aoi    = AoI(data, **kg.scope_kwargs(basin="Krishna"))   # basin -> basin_name, etc.
static = aoi.mws.static.df()
annual = aoi.mws.between("2015-01-01", "2021-12-31").annual.df()
table  = kg.indicator_table(annual, static, ["precip_mean", "dg_mean", "aquifer_class"])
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

An expression can mix values aggregated per MWS with per-year values. `_merge` aligns them by taking the first value of the per-year side. Missing indicators become null columns and are reported, so one missing field does not stop the run.

## 5. Contexts

```python
inds = kg.context_inputs(("aquifer", "canal"))     # indicators the context classes need
table = kg.add_contexts(table, dims=("aquifer", "canal"))
```

This adds `ctx_aquifer`, `ctx_canal`, and so on, using the class conditions in the context registry. The first class whose condition holds wins. A dimension is skipped, with a `[data]` note, if its inputs are not in the table.

Contexts matter because edges hold only in some places. For example, `e003` holds only in hard rock, and `e006` only where there is no canal. The examples test an edge only in rows whose context matches the edge's `applies_in`.

## 6. Signals and rules

```python
inds, dims = kg.inputs_for("groundwater.over_extraction")   # what to compute first
table = kg.add_contexts(kg.indicator_table(annual, static, inds), dims)
table = kg.evaluate_rule(table, "groundwater.over_extraction")
# adds groundwater.over_extraction__holds and groundwater.over_extraction__intensity
print(kg.explain("groundwater.over_extraction", ["sig_dg_decline"]))
```

`grade_signal` grades a signal the way SEFT does:

- 0 below the threshold.
- 0.5 at the threshold, rising linearly to 1 at the severe threshold.
- Thresholds can depend on context (`when: ctx.aquifer == 'hard_rock'`).
- If there is no absolute threshold, percentiles of the area are used instead.

`evaluate_rule` grades each signal the rule needs, then compiles the rule's trigger and intensity:

- The trigger and intensity can use `ntrue`, `nknown`, `avg`, `max`, `min` and graded signals (`<signal>_g`).
- A missing signal becomes null and is reported.
- The system gate (archetype shares) is skipped, with a gap line, because archetypes are not yet in the KG.

`explain` turns the rule's derivation into sentences. Each sentence says which concept the signal observes and how that concept reaches what the rule asserts. If SEFT uses a signal that the KG does not link to the rule, the sentence says so.

## 7. Checks

| Call | What it does |
|---|---|
| `kg.check_sign(observed, edges)` | compares an observed association (a correlation or a difference) with the sign the KG expects along an edge or path. Returns `agrees with the KG`, `disagrees with the KG`, or `KG sign unclear` when an edge has sign `?`; in that case the result is evidence about the edge, not a test of it |
| `kg.caveats(*observation_edge_ids)` | prints the scale mismatch and known bias recorded on each observation edge, for example "modelled delta G leans negative", or "stage of extraction is a block figure" |

## 8. What kglens does not do

- **It does not choose entry points.** Each example names its starting concepts and edges in code (`kg.concept("well_failure")`, `kg.into("groundwater_storage")`). A query is turned into KG ids by hand.
- **It does not filter traversals.** `into` and `out_of` are one hop and return every causal edge.
- **It does not change the KG.** No write-back to `grounded-kg/`, `derived/` or `entity-data/`.
- **It does not confirm column names.** `columns.json` is generated from the indicator expressions and is marked `unconfirmed`.
- **It uses little of CoRE Lens.** It takes DataFrames from CoRE Lens and computes in Polars. It does not yet use CoRE Lens's `stats` namespace or `Result.derive`.

## 9. Testing

```sh
python examples/tests/make_synthetic_data.py /tmp/synth   # synthetic CoRE Lens data root
bash examples/tests/run_all.sh                            # all 9 kg_guided.py and 9 baseline.py
python examples/build_index.py                            # examples/index.json for the browser; checks every KG ref exists
```

The synthetic data only shows that the code runs. It says nothing about whether the answers are right.
