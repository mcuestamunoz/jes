# Cursor Policy — Review v0

Second Operation. Stresses Validate / Evidence without mutating the system.

## Objective

> Transform a review Cycle Intent into an **Evidence** artifact.

## Inputs

- Live Engineering State
- Existing `.jes/artifacts/*` (and minimal runtime files if none)

## Non-inputs

- Cognition docs
- Auto-fix / patch generation
- Mode transitions

## Behavior

1. Require Selection `operation=Review`.
2. Set `active_operation=Review`.
3. Inspect artifacts/files with deterministic heuristics.
4. Write `.jes/artifacts/evidence.md`.
5. Clear `active_operation`; leave mode unchanged.

## Documentation check (reviewer duty)

Review of a change verifies the closure checklist in [`integrations/agent_sdk/templates/work_order.md`](../../agent_sdk/templates/work_order.md) against the diff: cited paths and symbols exist, counts the change invalidated are updated or linked, and docstrings and comments in the touched code match the behavior left behind. The rule is [`rules/documentation_rules.md`](../../../rules/documentation_rules.md).

[`integrations/cursor/runtime/review.py`](../runtime/review.py) does not perform that check. It writes Evidence from its own heuristics and does not mutate the system.

## Command

```bash
python3 integrations/cursor/runtime/review.py run
```
