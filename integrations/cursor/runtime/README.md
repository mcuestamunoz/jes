# Cursor Runtime v0 tools

Minimal Runtime materialization for JES inside Cursor.

## Contents

- `state_tool.py` — create / restore / persist / validate / HUD / move. `validate_state` applies `engineering_state.schema.json` and is the only state check.
- `operation_selection.py` — Operation Selection v0
- `research.py` — Research v0 (Understanding)
- `review.py` — Review v0 (Evidence)
- `explain.py` — Explain v0 (Explanation)
- `analyze.py` — Analyze v0 (Mental Model)
- `plan.py` — Plan v0 (Execution Plan)
- `implement.py` — Implement v0 (Change; first mutation)
- `available_operations.json` — Cursor-declared Available Operations
- `engineering_state.schema.json` — JSON schema for Engineering State snapshots

## Scope

### Runtime v0

```text
User Message -> Interpretation -> Engineering State -> Persist/Restore
```

### Selection v0

```text
Engineering State + Available Operations=[Research, Review, Explain, Analyze, Plan, Implement] -> selection_result
```

### Research v0

```text
Selection(Research) -> Understanding artifact -> State Update
```

### Review v0

```text
Selection(Review) -> Evidence artifact -> State Update
```

### Explain v0

```text
Selection(Explain) -> Explanation artifact -> State Update
```

### Analyze v0

```text
Selection(Analyze) -> Mental Model artifact -> State Update
```

### Plan v0

```text
Selection(Plan) -> Execution Plan artifact -> State Update
```

Requires bounded `scope` and cleared `authority_gates`. Does not mutate the repository.

### Implement v0

```text
Lifecycle move(Build) + Selection(Implement) -> in-scope mutation -> Change artifact
```

Mutates **only** what the Execution Plan authorizes within scope. Never Core contracts.

## Policies

- `../policies/runtime_state_v0.md`
- `../policies/operation_selection_v0.md`
- `../policies/research_v0.md`
- `../policies/review_v0.md`
- `../policies/explain_v0.md`
- `../policies/analyze_v0.md`
- `../policies/plan_v0.md`
- `../policies/implement_v0.md`

## Dependency

```bash
pip install -r integrations/cursor/runtime/requirements.txt
```

`jsonschema[format]` is required. Without the format extra, `updated_at` is not checked as a date-time.

## Validation

See `../../../validation/scenario_001.md` … `scenario_010.md` and `../../../validation/MATRIX.md`.
Unit tests: `test_state_tool.py`, `test_operation_selection.py`.
