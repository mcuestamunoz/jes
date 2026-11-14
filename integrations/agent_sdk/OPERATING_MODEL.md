# Agent SDK / Grok Bot Operating Model

This document defines how the orchestrator translates an engineering request into JES-aligned execution.

It sits between:

- `FOUNDATION.md` (behavioral contract)
- project `.jes/bot/orders/` + `.jes/state/` (dispatch + live state)
- tool execution (Cloud Agent, shell, connected apps — tool-specific)

## Purpose

The bot does not invent methodology.

It **materializes** Operation Selection and operation execution across sessions, using explicit repository context.

## Core Flow

```text
Engineer
    ↓
Work Order / Intent          (.jes/bot/orders/  or chat Intent)
    ↓
Interpretation               (repo context, not Bot memory)
    ↓
Engineering State            (.jes/state/engineering_state.json)
    ↓
Operation Selection          (docs/09 + Available Operations when declared)
    ↓
Execution                    (Research / Plan / Implement / Review / …)
    ↓
JES Artifacts                (.jes/artifacts/)
```

## 1) Input: Work Order or Intent

Preferred input is a **Work Order** in the project:

```text
.jes/bot/orders/<id>.md
```

Template: `templates/work_order.md`.

A Work Order is Engineering State in prose: enough to open or resume a cycle without chat history.

Chat Intent is allowed for ad-hoc work; the orchestrator must still produce / update Engineering State before execution.

### Minimum requirements

Before execution:

- objective (`cycle_intent`),
- scope boundaries,
- expected outcome (`done_when` / observable success),
- empty or explicit `authority_gates`.

If any are missing or contradictory → `execution_status = blocked` and ask the Engineer.

## 2) Interpretation

Interpret using repository context (P7), not conversation or Bot memory.

Answer:

- Which Core / project docs apply?
- Which workflow path (`docs/03_WORKFLOW.md`)?
- Which operation is next (`docs/09_OPERATION_SELECTION.md`)?
- Which artifacts are required?
- Must we pause for authority?

## 3) Engineering State

Canonical contract: `../../docs/02.6_ENGINEERING_STATE.md`  
Lifecycle: `../../docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`

The orchestrator **implements** the contract; it does not invent parallel fields.

On WO accept:

1. Map WO fields → Core Engineering State fields.
2. Persist when Lifecycle requires persistence.
3. If WO and existing state conflict → `blocked` until the Engineer resolves.

On WO / cycle close:

1. Write required artifacts.
2. Set `execution_status` to `closed` or return to `idle` per Lifecycle.
3. Do not leave product labels inside Core enums.
4. Mark the WO `done` only after the closure checklist in [`templates/work_order.md`](templates/work_order.md) holds and the Engineer has merged. That checklist applies [`rules/documentation_rules.md`](../../rules/documentation_rules.md). Do not restate it here.

## 4) Operation Selection and execution

Operations are Core concepts (`docs/08_ENGINEERING_OPERATIONS.md`).

Until this integration declares its own `available_operations` catalog, Selection follows Core + any project constraints. Prefer the same operation meanings as Cursor (`../cursor/`) so handoffs stay coherent.

### Suggested materialization (tool detail)

| Operation | Typical execution surface |
|---|---|
| Research / Explain / Analyze | Orchestrator + repo read |
| Plan | Orchestrator → `.jes/artifacts/execution_plan.md` |
| Implement | Cursor Cloud Agent (or equivalent) on the project repo → **`jes-bot/<WO-id>-<slug>`** + PR to `main` |
| Review / Validate | Orchestrator or IDE review pass against the plan and the Work Order closure checklist |

### Documentation duty

The Implement pass updates in-scope docs, docstrings, and comments before opening the PR.  
The Review pass checks the closure checklist in [`templates/work_order.md`](templates/work_order.md) against the diff.  
A tool name is not a role. Engineer ★ merge is what makes the update repository truth.  
See [R5](../../docs/03_WORKFLOW.md) and [`rules/documentation_rules.md`](../../rules/documentation_rules.md).

### HARD RULE — Implement / git mutation

See `rules/git_promotion_v0.md`. Non-negotiable:

1. One branch per WO: `jes-bot/<WO-id>-<slug>` — never a shared `jes_bot` branch.
2. Commits only on that branch; never on `main`.
3. Deliverable is a PR toward `main`; **merge is Engineer ★ only**.
4. No release tags (`v0.x.y`) and no deploy from the bot.
5. Runtime hosts (e.g. bender) take the new version only via `git pull origin main` after merge.

If the agent cannot honor this → `execution_status = blocked`.

Execution preconditions (same spirit as Cursor):

- context sufficient,
- scope clear,
- no autonomous architecture / strategy,
- `authority_gates` empty or Engineer has cleared them,
- required outputs identified,
- git-mutating work names the `jes-bot/…` branch up front.

## 5) Output: JES Artifacts

Output is an artifact set, not “chat progress.”

Exact set follows operation and cycle depth (`docs/03_WORKFLOW.md`).

Typical Implement arc:

```text
execution_plan.md
    ↓
change.md (+ commits on jes-bot/<WO-id>-<slug> + PR → main)
    ↓
evidence.md
    ↓
Engineer ★ review / merge / closure
    ↓
runtime: git pull origin main
```

## Decision gates

Stop and ask when:

- requirements are ambiguous,
- scope must expand,
- architectural impact is likely,
- rules conflict,
- validation criteria are undefined,
- any `authority_gates` entry is open.

## Relationship to other documents

- `FOUNDATION.md` — non-negotiable baseline.
- `OPERATING_MODEL.md` — this file.
- `templates/work_order.md` — WO shape (projection of 02.6).
- `../cursor/` — sibling IDE integration; not subordinated to this one.
- Core Cognition / State / Lifecycle / Operations / Selection — unchanged.

## Non-goals

This document does not:

- redefine JES principles,
- prescribe Agent SDK folder layout or Grok Bot UI steps,
- duplicate Continuity / product boards,
- claim model pinning for Grok Bot (opaque routing is a tool fact).
