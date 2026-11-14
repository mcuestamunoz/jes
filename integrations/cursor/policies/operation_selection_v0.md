# Cursor Policy — Operation Selection v0

Implements Core `docs/09_OPERATION_SELECTION.md` inside Cursor.

`operation_selection.py` is a jes-internal reference script. It is not installed into other repositories. Portable state commands are `jes state` and `jes check`.

## Available Operations (Cursor v0)

```text
Research
Review
Explain
Analyze
Plan
Implement
```

Declared in:

- `integrations/cursor/runtime/available_operations.json`

## Behavior

```text
Engineering State
+ Available Operations
(+ optional user message)
        ↓
selection_result:
  selected | ambiguous | unavailable
```

Rules, owned by `select` and `advances_cycle_intent` in `integrations/cursor/runtime/operation_selection.py`:

1. Never invent operations outside Available Operations.
2. Never rank or score. One coherent operation → `selected`. Several → `ambiguous`. None → `unavailable`.
3. Do not mutate Engineering State. Do not run the operation.
4. `MODE_COMPAT` in `src/jes/check.py` (imported by `operation_selection.py`): Research = Explore or Model, Explain = Explore, Analyze = Model, Review = Validate, Plan = Plan, Implement = Build. Review is coherent when the mode matches. Validate, Document, and Refactor have no pair there.
5. Explain, Analyze, Plan, and Implement also require the intent-text checks in `advances_cycle_intent`. Plan and Implement require bounded scope and empty `authority_gates`. Implement also requires empty `open_questions`, a `coherence_checklist`, and `.jes/artifacts/execution_plan.md`. Research yields to Explain or Analyze only when that operation is in the catalog and the intent text matches, as in rule 6.
6. If Explain is not in the catalog, an explain-shaped Explore intent selects Research. If Analyze is not in the catalog, an analyze-shaped Model intent selects Research.
7. `current_mode = Build` with only `Research` available → `unavailable`.

## Manual commands

```bash
python3 integrations/cursor/runtime/operation_selection.py available
python3 integrations/cursor/runtime/operation_selection.py select
```

## Core touch test

Selection must not modify:

- `docs/02.5_ENGINEERING_COGNITION.md`
- `docs/02.6_ENGINEERING_STATE.md`
- `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`
- `docs/08_ENGINEERING_OPERATIONS.md`
- `docs/09_OPERATION_SELECTION.md`


## Materialization status (Implement v0)

- Updated: 2026-08-05T17:18:16Z
- Change authorized by Execution Plan + bounded scope.
- Catalog synced to `runtime/available_operations.json`.
- No Core contracts modified.
