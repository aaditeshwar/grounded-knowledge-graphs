# Methodology of the LLM loop

## Question

When an LLM writes CoRE Lens code for a question, does grounded clarification from the KG make the code better? The clarification comes from queries the LLM itself plans and KGLens answers. "Better" means: it computes the right things, in the right places, expecting the right signs, and it says what cannot be known.

## Design

For each of the nine questions:

1. **Planning (LLM).**
   - The planner gets a system prompt describing the KG, the KGLens query catalogue (nine query types with their parameters and uses), and a trimmed list of concepts with three aliases each, conditions and context classes.
   - It returns JSON: up to five queries with parameters and a one-line reason each.
   - Smaller models can be asked for query types only (`--plan-mode types`), in which case the script fills the parameters by string matching. Planning can also be skipped, with types chosen by keywords (`match`).
2. **Answering (KGLens).**
   - `kgquery.ask` runs each query. Parameters may be ids or phrases; phrases are resolved through labels and aliases, and the resolution is logged.
   - If a plan lists conditions but describes none, the script adds descriptions of the top two, marked as a script follow-up.
3. **Clarification.**
   - `compose_clarification` joins the answers' notes.
   - It appends, once, every indicator expression and context-class definition they mention, and a legend of SEFT's expression language.
   - It is capped at 45% of the model's context window. The notes are trimmed evenly; the definitions are always kept.
4. **Code, twice (LLM).** Both code prompts have the same parts:
   - the same system prompt;
   - the same short CoRE Lens reference (`corelens_api.md`);
   - the same list of probable column names;
   - the same question;
   - the same output instruction.
   
   The KG-guided prompt adds only the clarification and one paragraph asking the model to use it, cite KG ids, and say where something cannot be measured. The no-KG prompt is the control.
5. **Running.**
   - The reference script and both LLM scripts run unmodified on the same data.
   - Where a question names a place the cached real data does not cover, all three run on a stand-in (see below).
   - Outputs, exit codes and run times are logged.

## The demonstration run (`runs/demo`)

- **Model.** Claude Opus 5.5 in all three roles. No API key was available here, so the `files` backend was used: the script wrote each prompt to a file, and a fresh Claude Opus 5.5 instance wrote the response file.
  - There were three instances, one per role: planner, coder without KG, coder with KG.
  - Each was told to use only the prompt files, not to read the repository, the KG, the example code or other responses, and to treat each prompt independently.
- **Contamination checks.**
  - The no-KG coder never saw a plan or a clarification.
  - Within a role, one instance saw all nine prompts of that role, so answers to later questions may have been shaped by earlier ones.
  - The prompts were hashed before the responses were collected and checked unchanged afterwards.
- **Plan mode:** `full` (the context window is large).

## Data for the outputs

`../realdata/build_real_root.py` converts the CoRE Stack tehsil data cached in the SEFT repository (commit a77407d) into a CoRE Lens data root. It covers 571 micro-watersheds in seven tehsils, agricultural years 2017–2024:

- Baramati, Bhor and Daund in Pune, Maharashtra (Krishna basin, Bhima sub-basin);
- Basantrai, Mahagama, Pathargama and Sundarpahari in Godda, Jharkhand (Ganga basin).

The conversion:

- recomputes delta G as P − ET − runoff;
- rescales precipitation to SEFT's district rainfall normals;
- writes seasonal totals as dated sub-annual rows;
- uses placeholder geometries.

**Stand-ins.** Questions about other places (Godavari, Luni, Nashik, Barmer) run on a stand-in: the cached data relabelled to the named place, the same for all three scripts. For example, Godda is labelled as the Godavari basin. Every output states its stand-in. A stand-in tests whether the code runs and what it does with real numbers; it does not answer the question for the place named.

**Other run sizes.** An Ollama or API run can reuse the same data root and runner: `python ../realdata/run_outputs.py --run runs/<name>`.

## How to compare

The browser's Code generation tab shows, for each question:

- the KG subgraph, marking the elements both the reference and the LLM's clarification use, and those only one of them uses;
- the reference reasoning steps;
- the LLM loop (plan, KGLens answers, clarification and prompts);
- the three scripts with their outputs.

Measures shown:

- **Coverage.** For each reference step, the share of its KG elements that the clarification carried and that the KG-guided code uses.
- **Surface.** Lines of code, KG edges and rules cited, context classes used, CoRE Lens stats methods used, and whether the script ran.
- **Output.** What each script printed on the same data.

These measures say whether the KG's knowledge reached the code. They do not say whether the answer is right. That needs reference answers from people who know these places, scored with a rubric (helper problem H5), and a run on data that covers the places named.

## Known limitations

- **One model, one run.** Temperature does not apply to the files backend; another instance may write different code.
- **The reference author knew the KG.** It is an upper reference, not a blind one (see `../METHODOLOGY.md`).
- **Column names are unconfirmed** for CoRE Lens's own build. Scripts that fail on a column name may run on the real build, and the reverse.
- **The clarification describes indicators in SEFT's expression language.** In the demo this steered the KG-guided code towards plain Polars and away from CoRE Lens's stats methods. One remedy is a mapping from expression functions to CoRE Lens calls in the clarification; it is not yet tested.
