# entity-data/: instance records about CoRE Stack entities

The knowledge graph holds types of relationships only. Everything about a named CoRE Stack entity and a time period is an **instance record**, kept in JSON files here and linked to the graph by id. Instance records are how the graph is tested and enriched: many records on one edge become evidence for or against it, and records that agree only in some settings add a context to it.

Each file is `{"_meta": {...}, "records": [...]}`. All records share one envelope:

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique within the file, e.g. `lbl_seft_0001`, `ans_0001`, `stm_0001` |
| `record_type` | yes | `label`, `community_answer`, `community_statement`, `observation` or `assertion` |
| `entity` | yes | The CoRE Stack entity: `{"type": "mws" \| "waterbody" \| "village" \| ..., "id": "<CoRE uid>", "state", "district", "tehsil"}` |
| `related_entity` | for cross-entity records | A second entity: `{"type", "id"}` if it has a CoRE id, else `{"type", "description"}`, plus `"relation"`, an SEM relation such as `upstream`, `downstream`, `contains`, `within`, `zone_of_influence`, `uphill` |
| `period` | yes (may be `null` with a `note`) | `{"start": "YYYY-MM", "end": "YYYY-MM", "label": "2024-25", "convention": "agricultural_year" \| "calendar"}`. CoRE's agricultural year runs July to June |
| `collected` | for answers and statements | `{"date": "YYYY-MM-DD", "by": "steward" \| "cso" \| "researcher" \| "gram_sabha", "channel": "commons_connect" \| "field_visit" \| "report" \| "meeting"}` |
| `kg_refs` | yes | Graph elements the record bears on: `{"conditions": [...], "edges": [...], "variables": [...], "question": "<question id>", "pathway": "<SEFT pathway>"}`; only the keys that apply |
| `value` | yes | Depends on `record_type` (below) |
| `text` | for answers and statements | The words as given, untranslated if that is how they were recorded |
| `source` | yes | `{"type", "name"?, "file"?, "document"?, "page"?}` |
| `reliability` | no | A weight from the settings file; `null` until set |
| `review_state` | yes | `raw`, `validated`, `reviewed`, `rejected`, or `carried_over` (imported from an existing file) |
| `note` | no | Anything a reviewer should know |

`value` by record type:

- `label`: `"holds"` or `"does_not_hold"` for the referenced conditions; `scope` says how the label maps to them (for SEFT pathways: any of the pathway's conditions).
- `community_answer`: `{"option": "<option id>", "label": "<option text>"}` for a question in `questions.json` or a Commons Connect form.
- `community_statement`: `{"claim": "<edge id or 'new'>", "sign": "+" | "-" | "unclear", "from_variable": "...", "to_variable": "..."}`; a statement with no matching edge uses `"claim": "new"` and becomes a candidate edge.
- `observation`: `{"value": <number>, "unit": "...", "precision": "exact" | "approximate" | "range" | "qualitative"}`.
- `assertion`: written by a rule run: `{"value": "holds" | "does_not_hold" | "unknown", "intensity": 0-100, "rule": "<rule id>", "rule_version": "...", "unknown_inputs": [...]}`.

## Files

| File | What it is |
| --- | --- |
| `labels_seft_groundtruth.json` | SEFT's `config/groundtruth/final_ground_truth.json` converted by `transform_seft.py`: one label per MWS per pathway, referencing the pathway's rule conditions. The source file records no period, so `period` is `null` |
| `community_answers.example.json` | Illustrative only: the format for answers to SEFT's community questions. Not real data |
| `community_statements.example.json` | Illustrative only: the format for statements about named places, including a cross-entity statement. Not real data |
