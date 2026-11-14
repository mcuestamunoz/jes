# Documentation rules

Domain rules for project documentation. Foundational completion rule: [R-ENG-1](../docs/05_RULES.md).

## One fact, one owner

Each fact has one file that states it. Other files link to that file.
They do not restate the fact.

Cycle execution facts live in [`.jes/state/engineering_state.json`](../.jes/state/engineering_state.json) ([`docs/02.6_ENGINEERING_STATE.md`](../docs/02.6_ENGINEERING_STATE.md)).
Work Order queue status lives only in the Work Order (`status`: queued, accepted, done, cancelled).
Product progress lives in the one project file the project names. JES does not name that file.

Origin: P3, P4, and [`docs/02.6_ENGINEERING_STATE.md`](../docs/02.6_ENGINEERING_STATE.md) (do not duplicate derived facts).

## Cite symbols

A citation of code is a repository path plus a symbol (function, type, command, heading).
A line number is not a citation. Line numbers move.

Origin: P5, P7.

## Checks a project may automate

JES specifies the checks. The project writes the script, names its owner files, and decides how a symbol is resolved.

- Every cited path exists.
- Every cited symbol exists.
- A quantity the change invalidated is updated, or the doc links to the file that computes it.
- `.jes/state/engineering_state.json` uses only the enums in [`docs/02.6_ENGINEERING_STATE.md`](../docs/02.6_ENGINEERING_STATE.md).
- Work Order `status` is only the queue enum in [`integrations/agent_sdk/templates/work_order.md`](../integrations/agent_sdk/templates/work_order.md).
- The same fact does not hold two different values in two files.

Product inventories, phase labels, and hardware notes stay in the project.
