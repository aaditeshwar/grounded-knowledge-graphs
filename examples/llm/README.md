# KG-assisted code generation with an LLM

This folder sets up a comparison:

1. A user asks a question.
2. An LLM turns it into queries to KGLens, the query interface over the grounded KG.
3. KGLens answers with concepts, subgraphs and a note written in plain language.
4. An LLM writes analysis code on core-seft tables (`import coredata as cd`) twice, once without the KG's answer and once with it as clarification. Each time it first declares the tables, grains and columns it will use (JSON, column names limited to the schema), then writes the script.
5. Each script is checked (static check and a dry run) and repaired up to twice with the exact errors and valid alternatives.

The two scripts can then be compared. Everything sent to and received from the LLM is logged, and the log is shown in the KG browser's **Code generation** tab, beside the reference code.

```
question ──▶ [LLM] plan ──▶ JSON: [{"type": "enumerate_causes", "params": {"concept": "well_failure", "hops": 3}}, ...]
         ──▶ [KGLens] ask() ──▶ notes + subgraph JSON ──▶ clarification (Markdown, with indicator and context definitions)
         ──▶ [LLM] declare (JSON; columns from an enum of the schema) ──▶ [LLM] code, without clarification ──▶ code/<id>.baseline.py
         ──▶ [LLM] declare ──▶ [LLM] code, with clarification ──▶ code/<id>.kg.py
         ──▶ codecheck: static check + dry run ──▶ up to 2 repair rounds ──▶ outputs/<id>.llm_*.txt
```

## What the model is told about the data

Nothing in the prompts is written by hand about column names, and there is no list of forbidden names:

- `datadoc.api_text()`: the docstrings and signatures of `coredata.table / places / schema / need / corr / stand_in`, the cached places and stand-ins, and one example.
- `datadoc.columns_text()`: every column of each grain from `coredata.schema()` (name, unit, label, category values); condition rules one per line.
- The KGLens clarification names data only through the schema binding in `kgquery.py` (see `../KGLENS.md`).
- After the declaration step, the full schema entries of the declared columns (`datadoc.columns_detail`).

`python audit_prompts.py` checks that every name in backticks in these prompts is a column, a category value or an API function (0 unknown names for the nine examples; the old KG-guided prompts had 836 such mentions, 82 distinct names).

## Checks and repair (`codecheck.py`)

Static check (ast, nothing run): undefined names; attributes of `pl`, `cd` and Polars objects (DataFrame, Expr, Series, GroupBy, namespaces), introspected from the installed libraries; calls to `cd.*` and `pl.*` bound to their signatures, including a DataFrame argument given a string or a tuple; column strings in `pl.col`, `cd.need`, `df[...]` and column-taking methods, against the schema of the grain each table was loaded at, minus names the script creates; places passed to `cd.table`; a name created and read in the same `with_columns`; `.dt` / `.str` on a column of another dtype. Then a dry run (the cache is fast) turns the traceback into an issue. Every issue carries valid alternatives: the other grain, a category value, columns whose definition uses the name, close spellings, label words (`coredata.suggest`).

Issues are counted in four categories (logged per round in `checks`): `place/API`, `grain` (snapshot vs year), `column` (on no grain) and `python/polars`.

`python eval_checker.py runs/qwen25-14b/log.json runs/qwen25-14b-ctx runs/live/log.json` re-checks logged scripts. Scripts written for the old API are checked against `legacy/coredata.py`, which maps the old functions onto the new tables, so the evaluation measures their own mistakes.

## Files

| File | What it is |
|---|---|
| `kg_assist.py` | The helper script: the LLM backends, the three stages and the log |
| `datadoc.py` | Prompt text about the data, generated from coredata's docstrings and core-seft's schema |
| `codecheck.py` | Static check, dry run, suggestions and failure categories for generated scripts |
| `eval_checker.py`, `legacy/` | Re-check logged scripts and summarise what the checker catches |
| `audit_prompts.py` | Check that the prompts name no column that is not in the schema |
| `../kgquery.py` | The KGLens query interface: `ask()`, the query catalogue, concept vocabulary, clarification composer |
| `runs/demo/` | The demonstration run described below: `log.json`, one Markdown file per question with every prompt and response, `llm/` (the prompt and response files), `code/` (the generated scripts) and `outputs/` (what the reference and both LLM scripts printed on real CoRE Stack data) |
| `METHODOLOGY.md` | How the loop was run and how to compare its results |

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
| `--ids o5_krishna_wells_2022,e3_godavari_forest_recharge` | run only these questions |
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

There was no API key in this environment, so the run used the `files` backend. Each of the three LLM roles was played by a fresh instance of Claude Opus 5.5, which had seen nothing of this work:

1. a planner, which answered the 9 planning prompts;
2. a coder without the KG, which answered the 9 baseline code prompts;
3. a coder with the KG, which answered the 9 KG-guided code prompts.

Each instance was told to use only the prompt files, and not to read the repository, the KG or the example code. Within a role, one instance answered all 9 prompts, so it saw the other questions of the same role. Across roles nothing was shared: the coder without the KG never saw a plan or a clarification.

The reference script and both LLM scripts for each question were run on real CoRE Stack data for seven tehsils (`../realdata/`), with stand-ins for places outside them; 25 of the 27 ran to completion: all nine references, 8 of 9 LLM scripts without the KG and 8 of 9 with it. The column names are this repository's conversion, not yet confirmed against CoRE Lens's own build (`../CORE_LENS_ISSUES.md`, I9).

**Comparing with another model.** Run the same questions with, say, Ollama, using `--out runs/<model>`. Open the browser's Code generation tab and load `runs/<model>/log.json` with "Load another run's log.json". The prompts are built the same way for every backend, so the comparison is like for like. For the planning stage, use `--plan-mode full` for both, or note the mode each run used.
