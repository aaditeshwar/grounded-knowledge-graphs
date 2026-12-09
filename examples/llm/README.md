# KG-assisted code generation with an LLM

This folder sets up a comparison:

1. A user asks a question.
2. **Route.** A short LLM call decides what the question needs (`route.py`): `kg_only` (how or why things work, no numbers for a place), `data_only` (amounts, changes, comparisons or tests for named places), `kg_and_data` (numbers for places, where choosing what to compute needs causal knowledge) or `out_of_scope`. It also lists the places the question names, each as a subject or only an example, with the contexts the model believes the place has, and anything the question asks for that neither source holds. A place counts only if the question names it (the model may not pick a cached place for a question that names none; a place it renamed is replaced by the known place names found in the question). A `data_only` question that names no subject place stops with a request for one (`needs_place`); a `kg_and_data` question that names none is answered from the KG (`kg_only`) with a follow-up asking for a place to compute it on data. Generic words (upstream micro-watersheds, semi-arid areas, the district) are not places. An `out_of_scope` call is overturned when a missing place has a context profile or the question names a KG concept (by id, label or alias): an uncached place gets a stand-in, and a quantity the data lacks may have KG indicators. Each subject place is resolved to cached data: a cached tehsil, district or state; the cached districts of a basin; or, outside the cache, the district whose micro-watersheds match the place's contexts best (a stand-in, with its match score; a profile in `support/places.json` wins over the contexts the model gave, which only fill gaps).
3. For KG questions, an LLM turns the question into queries to KGLens, the query interface over the grounded KG, and KGLens answers with concepts, subgraphs and a note.
4. `kg_only`: two answers, one from the model alone and one from the KG note. No code.
5. Data questions: an LLM writes analysis code on core-seft tables (`import coredata as cd`): once without the KG, and for `kg_and_data` once more with the KG note. Each time it first declares the tables, grains and columns (JSON; places and column names limited to enums), then writes the script.
6. Each script is checked (static check and a dry run) and repaired up to twice with the exact errors and valid alternatives; a problem that comes back, or a script still failing after the repairs, is rewritten from scratch with every problem so far listed to avoid (one last check follows).
7. Each script's output answers the question, and is checked: did it print anything substantial, which columns and places did it use, and how do these compare with the reference script's.

Everything sent to and received from the LLM is logged, and the log is shown in the KG browser's **Code generation** and **Live chat** tabs.

```
question ──▶ [LLM] route ──▶ kg_only | data_only | kg_and_data | out_of_scope | needs_place, places resolved
   kg_only      ──▶ [LLM] plan ──▶ [KGLens] ──▶ note ──▶ [LLM] answer without and with the note
   data_only    ──▶ [LLM] declare ──▶ [LLM] code ──▶ codecheck + repair ──▶ run ──▶ [LLM] answer
   kg_and_data  ──▶ the data_only path without the KG, then plan ──▶ KGLens ──▶ note ──▶ the same path with the note
```

## Prompt budget, time limits and output checks

- **Budget.** Every prompt is assembled to fit the model's window minus room for the reply (`--context-tokens`, 82% of it less 2,500 tokens), at 3.2 characters per token. When it does not fit, the declared columns lose their descriptions first, then the KG note is replaced by a half and then a quarter-length version, then the full column list by a names-only list. The question and instructions come last, so a prompt that a server still cuts loses its least important part. What was shortened is logged under `budget`.
- **Declaration.** At most 4 tables, 25 columns, 6 filters; places limited to the question's resolved places; 700 output tokens. If it times out it is skipped and the code is written without it.
- **Time limits.** Each model call has a limit (`--llm-timeout` 300 s, `--route-timeout` 120 s, `--declare-timeout` 180 s). A routing timeout falls back to finding place names in the question; a plan timeout falls back to the keyword plan. Timeouts are logged under `timeouts`.
- **Environment.** Every code and repair prompt says that only the standard library, polars and coredata are installed.
- **Reference.** When the question is one of the examples, its reference script runs at the end of the question and its output is stored as `outputs.reference` (skip with `--no-reference`).
- **Output checks** (`output_checks` per script): lines and numbers printed (`thin` when a script ran but printed little), the columns and places it used, and, when the question has a reference script, the overlap of columns with it, the reference columns it did not use, and whether it used the same places.

## What the model is told about the data

Nothing in the prompts is written by hand about column names, and there is no list of forbidden names:

- `datadoc.api_text()`: the docstrings and signatures of `coredata.table / places / schema / need / corr / stand_in`, the cached places, and one example.
- The question's places, resolved by the routing step (`route.places_text`): the exact names to pass to `cd.table`, and what data each stands for.
- `datadoc.columns_text()`: every column of each grain from `coredata.schema()` (name, unit, label, category values); condition rules one per line. The year and season tables also carry every per-watershed column, and the season table every yearly column, so a question that needs several grains loads the finest one.
- The KGLens clarification names data only through the schema binding in `kgquery.py` (see `../KGLENS.md`).
- After the declaration step, the full schema entries of the declared columns (`datadoc.columns_detail`).

`python audit_prompts.py` checks that every name in backticks in these prompts is a column, a category value or an API function (0 unknown names for the nine examples; the old KG-guided prompts had 836 such mentions, 82 distinct names).

## Checks and repair (`codecheck.py`)

Static check (ast, nothing run): undefined names; attributes of `pl`, `cd` and Polars objects (DataFrame, Expr, Series, GroupBy, namespaces), introspected from the installed libraries; calls to `cd.*` and `pl.*` bound to their signatures, including a DataFrame argument given a string or a tuple; column strings in `pl.col`, `cd.need`, `df[...]` and column-taking methods, against the schema of the grain each table was loaded at, minus names the script creates; places passed to `cd.table`, and whether they are the question's places; a name created and read in the same `with_columns`; `.dt` / `.str` on a column of another dtype. Then a dry run (the cache is fast) turns the traceback into an issue. A script that ran is repaired only if it used other places than the question's; other static findings on it are logged as warnings. For a wrong call, the first docstring example of the function is given. For a Polars method or function that does not exist under an old name (`apply`, `map_dict`, `groupby`, `with_column`, `cumsum`, ...), the new name from Polars' own 0.19–1.0 renames is given first (`polars_renames.json`; suggestions only). Every issue carries valid alternatives: the other grain, a category value, columns whose definition uses the name, close spellings, label words (`coredata.suggest`).

**Deterministic fixes (`codecheck.autofix`, both scripts, before every check).** Mistakes that have exactly one correct form are corrected without asking the model, and each change is logged (`checks[...][round].autofixed`): a Polars method or function under its pre-1.0 name (from `polars_renames.json`, only when the new name exists); a text value in `.then()` / `.otherwise()` that is not a column (wrapped in `pl.lit()`); and a `cd.table(...)` whose columns are only on a finer grain (moved to the coarsest grain that has them). In the December runs the model kept the old names and string literals through every repair round even when the suggestion gave the fix. Also fixed this way: a Series method called on a one-column DataFrame (`df.select('place').unique().to_list()` becomes `.to_series().to_list()`), and the grain of a table passed to `cd.need` / `cd.corr` (not only one whose method reads the column).

**Flat per-year and per-season results (both scripts).** The year table repeats each micro-watershed's whole-period columns (`dg_mean`, `wl_cum`, `dg_share`, ...) in every year row, and the season table repeats the yearly ones in every season row. A script that groups such a column by year or season, keeps one year and averages it, or correlates within one year, prints the same number for every year: in qwen25-14b-v3, P2 (water-level change 2018-23 from `wl_cum`), P5 (water stress by season from `dg_share`) and O5 (2022 vs 2021) did this and the answers reported the flat numbers as findings. The check flags it (`constant`, category `grain`) when every column read there is coarser than the key, names the columns that do vary there (from the column's definition: `dg_mean = mean(hydro.delta_g)` points to `hydro.delta_g` by year and `hseas.delta_g` by season), and a script that ran is repaired for it. The declaration check flags a plan step by year or season (or a trend or change between years) on such a column in the same way, before any code is written.

**Hints added from the same run.** A DataFrame used inside an expression (`pl.col('a') < other.select('a')`): take one value with `.item()` or join; a missing column whose name is a data column plus a suffix (`dg_mean_mean`): an aggregate's alias, which exists only in the aggregated frame; an id-like name (`entity`, `id`, `watershed_id`): `mws_id` is the id.

**Rounds.** Up to `--repair-rounds` repairs; if a problem comes back or the repairs run out, one rewrite from the code prompt with all problems so far listed; the rewrite gets one repair of its own. If a script ran in some round and a later round (a repair for a flat or empty result) broke it, the version that ran is kept (logged as round `kept`).

**Plan in the declaration (both scripts).** The declaration now starts with up to five steps: a quantity the answer needs, the few columns that measure it (enum of the schema), an operation (summarise, compare groups, rank, trend, change between, correlate, test a difference, share meeting a condition, count) and what it is grouped by; at most 15 columns in all. The code prompt shows the plan, and the output check reports the share of planned columns the script used (`plan_columns_used`). This guides the no-KG script without the KG.

Issues are counted in five categories (logged per round in `checks`): `place/API`, `grain` (snapshot vs year), `column` (on no grain), `python/polars`, and `result`: a script that ran but printed an empty table (a filter matched nothing, often a context value absent from the place) or nothing at all, which gets a repair round too. A declaration whose filters or columns exist only on the year or season grain is moved to that grain, and a grain problem found by the check moves the declared tables before the next round.

`python eval_checker.py runs/qwen25-14b/log.json runs/qwen25-14b-ctx runs/live/log.json` re-checks logged scripts. Scripts written for the old API are checked against `legacy/coredata.py`, which maps the old functions onto the new tables, so the evaluation measures their own mistakes.

## Files

| File | What it is |
|---|---|
| `kg_assist.py` | The helper script: the LLM backends, the stages, budgets, time limits and the log |
| `route.py` | The routing step: prompt (generated from the KG and the schema), JSON schema, place resolution, messages |
| `datadoc.py` | Prompt text about the data, generated from coredata's docstrings and core-seft's schema |
| `codecheck.py` | Static check, dry run, suggestions and failure categories for generated scripts |
| `compare_answers.py` | Without-KG vs with-KG answers of a run: measured grounding (answer numbers found in the script's output), flat tables, KG ids cited, limits stated, column overlap with the reference; optional blind LLM judge (`--judge`) on grounding, logic, coverage and limits |
| `eval_checker.py`, `legacy/` | Re-check logged scripts and summarise what the checker catches |
| `audit_prompts.py` | Check that the prompts name no column that is not in the schema |
| `../test_questions.json` | Five routing test questions with the expected route |
| `../kgquery.py` | The KGLens query interface: `ask()`, the query catalogue, concept vocabulary, clarification composer |
| `runs/demo/` | The demonstration run described below: `log.json`, one Markdown file per question with every prompt and response, `llm/` (the prompt and response files), `code/` (the generated scripts) and `outputs/` (what the reference and both LLM scripts printed on real CoRE Stack data) |
| `METHODOLOGY.md` | How the loop was run and how to compare its results |

## Where the time goes

Every Ollama call logs Ollama's own timings beside the wall time (`stages[].ollama`: `load_s` loading the model, `prompt_s` reading the prompt, `gen_s` generating, `wait_s` the rest: Ollama's queue and the network) and when it started from the question's start (`at_s`). The browser shows them in the tooltip of each bar in the loop metrics, and marks a bar with a load or a wait. Requests ask Ollama to keep the model loaded for 30 minutes (`OLLAMA_KEEP_ALIVE_REQUEST`, default `30m`; Ollama's own default is 5 minutes). The live server loads the KG, the place list and the routing text, and asks Ollama to load the model, when it starts; each question asks Ollama to load the model in the background while it is being prepared. With `OLLAMA_URL` pointing at another machine, that machine's other work (a batch run, another live question) queues ahead of the live question: Ollama answers one request at a time unless `OLLAMA_NUM_PARALLEL` is set there.

## Live chat behind a web server

On a site that serves the repository as static files under a prefix (`https://act4d.iitd.ac.in/grounded-kg/browser/`), the page sends its API calls to `<prefix>/api` (`/grounded-kg/api/ask`, ...). A static server answers a POST there with 405 and a GET with 404, so live chat needs the API server running and that path forwarded to it:

```bash
SERVE_PORT=8090 python examples/llm/serve.py          # on the server, from the repository root (.env as usual)
```

After a SEFT pull that changes its knowledge pack or code, or after fetching new tehsils, run `python -m seft.cli update` in the SEFT checkout (with the same `CORE_SEFT_DATA`) before restarting the server; otherwise the first live question recomputes every cached district.

nginx:

```nginx
location /grounded-kg/api/ {
    proxy_pass http://127.0.0.1:8090/api/;            # strips /grounded-kg; the server's routes start at /api
    proxy_read_timeout 600s;
}
```

Apache (`mod_proxy`, `mod_proxy_http`): `ProxyPass /grounded-kg/api/ http://127.0.0.1:8090/api/ timeout=600` and the matching `ProxyPassReverse`. The page checks `<prefix>/api/health` when the live tab opens and, if nothing answers, says live chat is off instead of failing on Ask. Live questions run on the Ollama named by `OLLAMA_URL` in that server's `.env`, and queue behind any batch run using the same Ollama.

## The browser without the API server

The browser calls the API at `<prefix>/api`, where `<prefix>` is the path above `/browser/` (empty when `serve.py` serves it at the root; `/grounded-kg` for `https://host/grounded-kg/browser/`). When no API answers, as on a static copy of the repository, the code-generation tab reads `runs/index.json` (written by `kg_assist.py` after every question, beside the run folders, in the repository's `runs/` and in `examples/llm/runs/`), opens the newest run's `log.json`, offers the other runs in a selector (or `?run=<name>` in the address), re-reads the log every 15 s while a run is going, and loads each question's full JSON and code from its run folder. Live chat needs the API.

## Comparing the answers (`compare_answers.py`)

**A step of every question.** After the answers (and the reference script), `kg_assist.py` compares the two answers and logs the result in the question's JSON (`comparison`): the measured part always, and the blind judge unless `--no-judge` (stage `judge`, logged with its prompt like any other). The judge also sees the reference script's output, as a hand-written analysis to judge the choice of measures against, not as the only right answer. The browser shows it at the top of the **Contrast** tab, per question. For the live server, set `JUDGE=0` to turn the judge off. `EXAMPLES=all` in the environment or the repository `.env` makes `--examples all` the default of batch runs (the live server answers single questions and lists every example either way). `compare_answers.py RUN` recomputes the measured part of a finished run and the summary table (`comparison.md`); it keeps the judge scores made during the run unless `--rejudge`.

The point of the two paths is to see whether the with-KG answers are more grounded and logically stronger. `python compare_answers.py runs/<name>` writes `comparison.json` and `comparison.md` in the run folder. Measured, per answer: whether its script ran; the share of the answer's numbers (years and small counts excluded) found in its own printed output to the precision given, with the others listed; printed year/season tables with a column that is the same in every row; KG ids cited and how many are in the KG note; whether it states what the data cannot show and, for a stand-in, that it is one; column overlap with the reference script. With `--judge`, the model (or `--model`) scores both answers blind, in a shuffled A/B order, 1-5 on grounding, logic, coverage and limits, given the question, both printed outputs and the KG note for the with-KG answer, and says which is stronger. The judge sees the KG note only beside the with-KG answer, so it can check that answer's citations; it is told to judge only what the texts show. A same-model judge is biased toward its own style: use a different model for the judge when one is available.

The with-KG answer prompt now asks the model to tie each main finding to a KG link it supports or contradicts (with its id), say whether the place is in the link's context, and say which links the output cannot test. Before this, the with-KG answers of qwen25-14b-v3 cited no KG id in 6 of 8 questions, so the comparison could not show reasoning the answer did not write down.

## KGLens queries

`ask(kg, {"type": ..., "params": {...}})` runs one query and returns a `KGAnswer`. A `KGAnswer` holds:

- `note`: plain Markdown;
- `concepts`, `edges`, `indicators`, `rules`, `contexts`, `gaps`: structured results;
- `resolved`: how each phrase was mapped to a KG id;
- `warnings`.

| Query | Use it for |
|---|---|
| `find_concepts(text)` | KG concepts and conditions a phrase refers to, with aliases and indicators |
| `enumerate_causes(concept, context?, hops?)` | upstream causes: signs, mechanisms, the contexts each edge holds in, the net sign of each cause, what cannot be measured |
| `enumerate_outcomes(concept, context?, hops?)` | downstream effects, the same way |
| `explain_link(source, target, context?, max_hops?)` | every causal path between two concepts, with path signs, required contexts and the measurability of each concept |
| `find_confounders(source, target, hops?)` | other causes of the target that do not pass through the source, to control for or stratify by |
| `how_to_measure(concept)` | indicators with their expressions over CoRE Stack fields, signs, scale and biases; if the concept has no indicator, proxies seen downstream (through its effects) and upstream (through its drivers) |
| `list_conditions(about?, text?)` | derived stress and opportunity conditions about a concept or a phrase |
| `describe_condition(condition)` | how a condition is diagnosed: trigger, intensity, each signal's indicator and its thresholds (context-dependent ones included), the KG edges it rests on, gaps |
| `describe_contexts(dimensions? or concept?)` | context class definitions, and which edges each dimension switches |

Parameters are lenient, because an LLM fills them:

- A concept can be an id or a phrase. Phrases are matched through labels and aliases, and the answer reports what they were read as and the close alternatives.
- A context can be `{"aquifer": "hard_rock"}` or text such as `"hard rock, no canal"`.
- A list of concepts runs one query per item and merges the answers.
- Unknown query names close to a real one are mapped (`causes` → `enumerate_causes`).

`compose_clarification()` joins the answers into one note. Every indicator and context the answers mention is appended once, named as its data column (or as not in the data), and the note ends with which grain holds each name.

## Running it

```sh
# a local Ollama model (set num_ctx: Ollama's default context is too small for these prompts)
python kg_assist.py --backend ollama --model qwen2.5-coder:14b --num-ctx 16384 --out runs/qwen14b

# an API
python kg_assist.py --backend anthropic --model <model> --api-key-env ANTHROPIC_API_KEY --out runs/<name>
python kg_assist.py --backend openai --base-url https://api.openai.com/v1 --model <model> --out runs/<name>

# no API: prompts are written to runs/<name>/llm/*.prompt.md; put the replies in *.response.md and run again
python kg_assist.py --backend files --out runs/<name>
```

Options:

| Option | What it does |
|---|---|
| `--ids o5_krishna_wells_2022,p2_nashik_groundwater_change` | run only these questions |
| `--set all\|examples\|tests` | the examples, the five routing test questions (`../test_questions.json`), or both (default) |
| `--examples priority\|all` | the nine priority examples (default; `"priority": true` in `example.json`) or all twenty-two (adds eight data examples from `ques.csv` and five KG-only examples) |
| `--no-judge` | compare the two answers by measurement only; by default each question ends with a blind LLM judge of the two answers (one more model call) |
| `--llm-timeout`, `--route-timeout`, `--declare-timeout` | time limits for model calls (300, 120, 180 s) |
| `--questions my.json` | use your own questions, as `[{"id": ..., "query": ...}]` |
| `--plan-mode` | choose how planning is done (below) |
| `--context-tokens` | the model's context window, used to choose the planning mode and cap the clarification |
| `--repair-rounds` | repair rounds after the code check (default 2; 0 = check and log only) |
| `--max-queries` | the most KGLens queries to run per question (default 5) |

**Planning modes**, for models of different sizes:

| `--plan-mode` | The LLM is asked for | Prompt size (approx.) |
|---|---|---|
| `full` | query types and parameters; the prompt has the query catalogue and a trimmed concept list with aliases | 2.4k tokens |
| `types` | query types only; the script fills the parameters by string matching on the question | 0.9k tokens |
| `match` | nothing; query types come from keywords and parameters from string matching | none |
| `auto` (default) | `full` if it fits in 60% of `--context-tokens`, else `types`, else `match` | |

The code prompts are about 2k tokens without the clarification and 4.5k to 6k with it. The clarification is capped at 45% of `--context-tokens`.

When planning fails:

- If the plan cannot be parsed, the script falls back to the keyword plan and records that in the log.
- If the plan lists conditions but describes none, the script describes the top two and marks them `script follow-up` in the log. `--no-follow-up` turns this off.

## The demonstration run (`runs/demo`)

*This run predates the routing step, the core-seft rewrite and the December 2026 trim of the examples; it keeps the five questions that are still examples, for the record.* There was no API key in this environment, so the run used the `files` backend. Each of the three LLM roles was played by a fresh instance of Claude Opus 5.5, which had seen nothing of this work:

1. a planner, which answered the 9 planning prompts;
2. a coder without the KG, which answered the 9 baseline code prompts;
3. a coder with the KG, which answered the 9 KG-guided code prompts.

Each instance was told to use only the prompt files, and not to read the repository, the KG or the example code. Within a role, one instance answered all 9 prompts, so it saw the other questions of the same role. Across roles nothing was shared: the coder without the KG never saw a plan or a clarification.

The reference script and both LLM scripts for each question were run on real CoRE Stack data for seven tehsils (`../realdata/`), with stand-ins for places outside them; 25 of the 27 ran to completion: all nine references, 8 of 9 LLM scripts without the KG and 8 of 9 with it. The column names are this repository's conversion, not yet confirmed against CoRE Lens's own build (`../CORE_LENS_ISSUES.md`, I9).

**Comparing with another model.** Run the same questions with, say, Ollama, using `--out runs/<model>`. Open the browser's Code generation tab and load `runs/<model>/log.json` with "Load another run's log.json". The prompts are built the same way for every backend, so the comparison is like for like. For the planning stage, use `--plan-mode full` for both, or note the mode each run used.
