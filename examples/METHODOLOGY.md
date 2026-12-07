# How the reference code was written

Each KG example folder has a `kg_guided.py`: the **reference** answer to one question from the CoRE query list. It is code on core-seft tables in which every decision the KG can inform is taken from the KG and cited. The data-only examples have a `reference.py` instead, with no KG. The LLM-written scripts in `llm/` are compared against it.

The reference was written by hand, by the same author (Claude) who built the grounded KG, with full access to the KG, the derived rules and CoRE Lens. It is therefore not a blind baseline. It shows what KG-guided code looks like when the KG is used as fully as the author knew how, and so it is an upper reference point for the LLM loop. It is not ground truth: whether its answers are right needs reference answers from people who know these places (helper problem H5).

## Choosing the questions

From `ques.csv`, the queries were kept whose answers depend on causal structure or context rather than on looking up a CoRE Stack field: *why did X happen*, *is X related to Y*, *where is X a problem and what should be done*, *which places are similar in the ways that matter*. Five such examples remain (O2, O3, O5, E5, P5), each stressing the system differently; E2, E3, O1 and O4 were dropped in December 2026 to keep repeat runs short (they overlapped with these). Four data-only controls were added (P2, P3, P7 from `ques.csv`, and a census question), chosen because they need operations on the data, not a lookup.

## The steps, in order

Every reference script follows the same sequence. Each step is marked `# [Sn]` in the code and described in the folder's `example.json`.

1. **Map the words to concepts.**
   - Call `kg.suggest()` on the question, then write the chosen concept or condition ids out explicitly, with a comment saying why.
   - A phrase that names an event the data cannot see (wells drying) is mapped to its concept even when that concept has no indicator. The reasoning then has to go through its causes.

2. **Walk the graph from there.** The kind of question decides the traversal:

   | Question | Traversal |
   |---|---|
   | *why* | upstream from the outcome (`kg.upstream`) |
   | *what follows* | downstream (`kg.downstream`) |
   | *is X related to Y* | all paths between them (`kg.neighbourhood(...).paths`), with path signs |
   | *where is it a problem, what to fund* | the derived rules about the concepts reached (`sg.rules()`, `kg.rules_about`) |

   The traversed subgraph is cited, so every edge the reasoning stood on appears in the trace.

3. **Choose what can be tested.**
   - Keep the edges whose ends both have indicators.
   - Name the ones that cannot be tested (no indicator, sign unclear) as gaps rather than dropping them silently.
   - Write the hypotheses out explicitly and assert that each edge is in the traversed subgraph. If the KG changes so that an edge is no longer on the path, the script stops.

4. **Respect where each edge holds.**
   - An edge with `applies_in` (e006 only where there is no canal; e003 only in hard rock) is tested only in micro-watersheds of that context class.
   - Context effects (e089: hard rock amplifies the response of levels to storage loss) become strata.
   - Context classes come from the context registry, never from thresholds invented in the script.

5. **Measure with the KG's indicators, as SEFT defines them.**
   - Indicators are computed from their registry expressions (`kg.indicator_table`), so thresholds set on SEFT's definitions still apply.
   - The caveats recorded on observation edges decide how values are compared. Modelled delta G leans negative, so it is compared within a micro-watershed against its own baseline or through pooled percentiles. The stage of extraction is a block figure, so it is never used to rank micro-watersheds.

6. **Diagnose conditions with the derived rules, unchanged.**
   - SEFT's triggers and intensities are evaluated as they are (`kg.evaluate_rule`).
   - Each rule's grounding decides how much weight it carries. An ungrounded rule breaks ties; it never filters.
   - A system gate whose inputs are missing is skipped, and the run says so.

7. **Compute the statistics with CoRE Lens.**
   - `stats.anomaly`, `correlate` (with `group_by` set to the context class), `change(TREND)`, `test`, `similarity` and `aggregate`.
   - Where CoRE Lens could not do it, the script computes the same quantity in Polars and says why (`CORE_LENS_ISSUES.md`).

8. **Check the data against the KG.**
   - `kg.check_sign` compares observed associations with the sign the KG expects along an edge or path.
   - An unclear sign makes the result evidence about the edge, not a test of it.
   - A disagreement is reported as evidence against the edge in that place, or as a sign that the indicator misses the concept.

9. **Answer per place, and say what is unexplained.**
   - The output names which causes hold in which micro-watersheds, and which micro-watersheds no cause explains: candidates for field checks and for edges the KG lacks.
   - `kg.report()` ends the run with every KG element used.

## Conventions

- The reference code never writes to the KG, the derived rules or the entity data.
- Entry points are proposed by `suggest` but written out explicitly, so the trace can be checked against the question.
- The reference must run end to end. It was tested on synthetic data (`tests/run_all.sh`) and on the real CoRE Stack data of seven tehsils (`realdata/`).

## Limits

- **The author knew the KG.** The choices in steps 2 and 3 (which hypotheses to test, which proxy to use for a concept with no indicator) used knowledge of the KG that a code-writing LLM only gets through KGLens's answers. The gap between the reference and the LLM's KG-guided code therefore measures how much of that knowledge the clarification carries.
- **Column names are not confirmed** against CoRE Lens's own data build (I9). The real-data run uses this repository's conversion of SEFT's cached CoRE Stack data.
- **Only the KG was consulted.** The reference does not use published literature beyond what the KG and the derived rules already carry.
