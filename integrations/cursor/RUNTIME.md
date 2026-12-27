# Cursor Runtime

This document defines how JES lives inside Cursor.

It is not the Core contract for Cognition, State, or Lifecycle.  
Those contracts live in:

- `../../docs/02.5_ENGINEERING_COGNITION.md`
- `../../docs/02.6_ENGINEERING_STATE.md`
- `../../docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`

This document defines Cursor-specific materialization:

- when cycles are created or restored,
- how Engineering State is held in memory and persisted,
- how mode inference and movement occur during conversation,
- how state is shown (or hidden) to the Engineer,
- how Cursor prepares operation selection.

---

## Design principle

> The Engineer speaks in intentions.  
> Cursor maintains Engineering State.  
> State is invisible by default and visible only when useful or required by Governance.

Correct framing for daily use:

> The Engineer does not open Cursor to request code.  
> The Engineer opens Cursor to **start (or resume) an engineering cycle**.  
> They never need to name Operations; JES translates intent into Selection and execution.

Phase 3 discovers that daily flow by **building SelfMold with JES** and logging friction in `../../validation/FIELD_NOTES.md`.  
The Engineer Interface is designed later from those notes — see `../../validation/PHASE_3_ENGINEERING_WORKFLOW.md`.

The Engineer must not need to manage Modes, status enums, or state files manually for normal work.

---

## Runtime architecture

```text
User Message
    |
    v
Interpretation
    |
    +-- create / restore Engineering State
    |
    v
Session Memory (live Engineering State)
    |
    +-- optional persist -----> .jes/state/<branch>.json
    |
    v
Operation Selection (Core contract; Cursor declares Available Operations)
    |
    v
Operation Execution
    |
    v
State Update + Workflow Closure Check
```

---

## Runtime v0 (current materialization)

Portable state commands are installed with the `jes` package. They use the current directory (or `--root` / `--state`). They do not use `Path(__file__).parents[3]`. `--mode` is required. There is no English keyword list in the package.

```text
jes state new --mode <Mode>
jes state interpret --message "..." --mode <Mode>
jes state move --mode <Mode> --trigger <type> [--reason text]
jes state show
jes state validate     # same function as jes check
```

`jes.check.validate_state` is the pure check (schema first, then invariants). The schema is `src/jes/engineering_state.schema.json` (package data, one copy). `jes check`, `jes state validate`, and `cmd_validate` all call `check_path`, which uses `validate_state` on the JSON as stored; they do not rewrite the file. A file that still has only legacy `movement_trigger.note` is **invalid** for those commands until a writer persists `reason`. `jes state show` uses `read_state`, which copies `note` into `reason` in memory for output only and never writes `note` on save. Writers (`write_state`, `cmd_move`) copy `note` into `reason` and store only `reason`. `--note` on `jes state move` is a flag alias for that reason text.

**Per-branch state:** default path `.jes/state/<branch>.json` plus `<branch>.history.jsonl` (URL-encoded branch name). `git branch --show-current`, else `detached-<short-sha>`, else `default`; override `--branch` / `JES_BRANCH` (CI detached checkouts should set `JES_BRANCH`, e.g. GitHub Actions `JES_BRANCH: ${{ github.head_ref || github.ref_name }}`). Missing branch file → exit 2. `jes state migrate` alone imports legacy `engineering_state.json` + `history.jsonl` without deleting them.

**Atomic state writes:** `write_state` (`src/jes/state.py`) writes to a temp file in the state directory, flushes and `fsync`s it, then `os.replace`s onto the branch state file. Callers append branch `history.jsonl` only after `write_state` returns successfully, so a failed replace leaves the previous state and history unchanged.

`jes check` and `jes state` are optional. No rule requires them. Exit codes: 0 valid, 1 invalid (the error list), 2 a refused move, a missing or unreadable file, or a bad invocation.

`jes state new` and `jes state move` append one JSON line to the branch's `.jes/state/<branch>.history.jsonl`. Lines are only added. Nothing rewrites or deletes an older line. Each line points at a time, the modes, a Work Order id, `movement_trigger.reason`, the current git commit (`null` when `git rev-parse HEAD` fails — not a git repository, or a repository with no commits yet), and artifact paths (contract, report, tests) when those paths are known. It does not copy file contents. The file is part of the project git history. It is not listed in `.gitignore`. It is an index for finding refactors, deep reviews, and detailed documentation. It is never the source of truth. The code, contracts, Work Orders, and git win when they disagree with it. `jes state show --history` prints the lines. `--wo <id>` filters them.

`runtime/state_tool.py` is a jes-internal reference for `validation/scenario_*.md`. It still defaults to this repository's state file and still contains `infer_initial_mode`. That heuristic is not installed into other repositories. Operation scripts (`research.py`, `plan.py`, `implement.py`, and the rest) stay in this directory for the same reason.

Artifacts:

- `src/jes/state.py` (`jes state`)
- `src/jes/check.py` (`validate_state`, `check_path`)
- `src/jes/engineering_state.schema.json` (the only schema; `runtime/requirements.txt` installs the package)
- `runtime/state_tool.py` (scenario runner only)
- `policies/runtime_state_v0.md`
- `../../validation/scenario_001.md` … `scenario_003.md`
- project snapshot: `../../.jes/state/<branch>.json` (legacy `engineering_state.json` until migrate)

`state_tool.py` does not select or run an operation. Selection and the operations below are separate scripts. `commands/` and `prompts/` are reserved and empty.

## Selection v0 (current materialization)

`runtime/operation_selection.py` function `select` chooses from the catalog in `runtime/available_operations.json`:

```text
Research, Review, Explain, Analyze, Plan, Implement
```

Artifacts:

- `runtime/operation_selection.py` (`select`, `advances_cycle_intent`)
- `runtime/available_operations.json`
- `policies/operation_selection_v0.md`
- `../../validation/scenario_004.md`

Behavior:

- one coherent operation → `selected`
- more than one → `ambiguous` (no guess)
- none → `unavailable`
- Build with only Research available → `unavailable`
- an explain-shaped Explore intent selects Explain when Explain is in the catalog, and Research when it is not (same rule for Analyze in Model)

`select` does not mutate Engineering State and does not run the operation. The keyword checks live in `advances_cycle_intent`. There is no ranking.

Core files must remain untouched unless a real limitation appears. See `../../validation/CORE_MAINTENANCE.md`.

## Research v0 (current materialization)

First engineering Operation.

```text
Selection(Research)
  -> repository context ranking
  -> .jes/artifacts/understanding.md
  -> State Update (mode unchanged)
```

Artifacts:

- `runtime/research.py`
- `policies/research_v0.md`
- `../../validation/scenario_005.md`

Consumes Engineering State only (not Cognition docs).

## Review / Explain / Analyze v0

Non-destructive operations that fill the validation matrix without Core edits.

| Operation | Mode | Artifact | Scenario |
|---|---|---|---|
| Review | Validate | `.jes/artifacts/evidence.md` | `scenario_006` |
| Explain | Explore | `.jes/artifacts/explanation.md` | `scenario_007` |
| Analyze | Model | `.jes/artifacts/mental_model.md` | `scenario_008` |
| Plan | Plan | `.jes/artifacts/execution_plan.md` | `scenario_009` |
| Implement | Build | `.jes/artifacts/change.md` (+ in-scope mutation) | `scenario_010` |

Artifacts:

- `runtime/review.py`, `runtime/explain.py`, `runtime/analyze.py`, `runtime/plan.py`, `runtime/implement.py`
- `policies/review_v0.md`, `policies/explain_v0.md`, `policies/analyze_v0.md`, `policies/plan_v0.md`, `policies/implement_v0.md`
- `../../validation/MATRIX.md`

Available Operations catalog grows only to validate distinct Core facets.  
Plan is transformation-prep; Implement is the first mutating op (Execution Plan + scope only).

---

## Dual persistence model

Runtime memory and project persistence have different responsibilities.

```text
Runtime Memory
    |
    v
Live Engineering State
    |
    +------------------+
    |                  |
    v                  v
Session Cache     Persistent Snapshot
(transient)       (.jes/state/)
```

### Session memory

- Always exists while Cursor is working on a cycle.
- Holds the live Engineering State.
- Disappears when the session ends if nothing was persisted.

### Project persistence

Persist only when Lifecycle says persistence is required.

Canonical location:

```text
.jes/
└── state/
    └── engineering_state.json
```

Why project-local persistence:

- Cycle Intent belongs to the project, not to Cursor.
- Other tools (Claude Code, Codex, CLI, IDE adapters) must be able to restore the same cycle.
- Engineering State becomes a project property with a Cursor materialization, not a Cursor-owned secret.

Persistence rules follow `02.7_ENGINEERING_STATE_LIFECYCLE.md`:

- persistable, not necessarily persisted,
- persist state fields only,
- rehydrate derived Mode meaning from Cognition on restore.

---

## Cycle creation and restoration

### Create when

- Engineer provides an explicit Cycle Intent,
- no compatible open persisted cycle exists.

### Restore when

- Engineer resumes an existing objective,
- handoff occurs,
- a new conversation continues the same Cycle Intent/scope,
- Lifecycle persistence indicators are present (`awaiting_approval`, multi-session work, explicit pause).

### No state when

- casual help without Cycle Intent,
- ephemeral clarification with no cycle identity.

Rule:

> Cycle identity follows Cycle Intent (and scope), not chat session identity.

---

## Initial mode inference

`jes state interpret` and `jes state new` take `--mode` and do not read the message for a mode. They work in any repository.

`state_tool.py` `infer_initial_mode` is the jes-internal scenario heuristic. It looks for English substrings. `explanation` contains `plan`, so that word is classified as Plan. The package does not call it. The lifecycle contract in `../../docs/02.7_ENGINEERING_STATE_LIFECYCLE.md` still asks Interpretation to use repository context and approved decisions. Neither the package nor the scenario script does that. The gap is recorded in `../../validation/FIELD_NOTES.md` (2026-11-14).

The lifecycle contract in `../../docs/02.7_ENGINEERING_STATE_LIFECYCLE.md` still asks Interpretation to use repository context and approved decisions, and to stop when the mode is unsafe. The script does not do that. The gap is recorded in `../../validation/FIELD_NOTES.md` (2026-11-14).

---

## Mode movement during conversation

`jes state move` (`src/jes/state.py` `cmd_move`) is the movement the package performs. The scenario script calls that function:

- requires `movement_trigger.type` in the schema enum,
- stores optional text in `movement_trigger.reason` (`--note` is a flag alias; the field is `reason`),
- refuses while `authority_gates` is non-empty,
- sets `coherence_checklist` on Build and Validate, and clears it on other modes,
- moves `interpreting` to `active`.

Before it writes, it runs `validate_state`. A move that would break invariants 2, 3, 7, 8, or 9 is refused and the file is left unchanged. It does not ask for confirmation.

Invariant 3 is **strict** in the package: a Build move is refused while `open_questions` is non-empty unless the snapshot is already `blocked`. Core prose still mentions a minimum-cycle exception; this repository records an Engineer decision (2026-11-14) not to add fields for blocking questions or accepted minimum cycle — see `../../validation/FIELD_NOTES.md` (item 6). Invariant 9's "satisfied artifacts" half is not checked. Mechanical checks live in `src/jes/check.py`.

---

## Visibility: Engineering HUD

State is **invisible by default**.

No permanent status line.

When visibility is required, Cursor presents a compact **Engineering HUD**:

```text
────────────────────────────
Cycle
Design Planner

Mode
Validate

Status
Blocked

Open Questions
2
────────────────────────────
```

Show HUD when:

- Engineer asks where we are,
- status is `blocked`,
- status is `awaiting_approval`,
- Engineer enables verbose/runtime visibility.

Do not dump the full state contract into normal conversation.

---

## Operation Selection (integration hook)

Cursor does not jump from State to execution by improvisation.

After Interpretation has a coherent Engineering State, Cursor invokes Core **Operation Selection**:

```text
Engineering State
  + User Message
  + Repository Context
  + Available Operations (declared by Cursor)
        |
        v
selection_result (selected | ambiguous | unavailable)
```

Canonical contract:

- `../../docs/09_OPERATION_SELECTION.md`

Cursor responsibilities:

- declare Available Operations for this runtime,
- invoke Selection,
- execute only when `status = selected`,
- clarify when `ambiguous` or `unavailable`.

Cursor does not redefine selection semantics.

---

## Contradiction and recovery

The Python scripts do not implement this table. `cmd_move` only does what the previous section says. A session still owes the engineer the behavior below; the code will not produce it by itself.

| Situation | Runtime behavior |
|---|---|
| Engineer asks for Build while Explore is incomplete | ask/clarify or `awaiting_approval`; do not silent-build |
| Engineer rejects current model | movement to Model/Explore with `evidence`/`clarification` |
| Restored state conflicts with repo | `blocked` + open questions; revalidate before active work |
| Engineer cancels work | `cancelled`; clear live cycle; keep archive only if useful |

---

## Relationship to other Cursor docs

| Document | Role |
|---|---|
| `FOUNDATION.md` | baseline behavioral contract |
| `OPERATING_MODEL.md` | Intent → Interpretation → Execution translation |
| `RUNTIME.md` (this file) | how JES cycles/state/lifecycle live inside Cursor |
| `commands/` | reserved, empty |
| `prompts/` | reserved, empty |
| `rules/`, `skills/`, `subagents/` | reserved, empty |
| `policies/` | policy for each script that exists (`runtime_state_v0.md` through `implement_v0.md`) |
| `runtime/` | the scripts this document describes |

---

## Non-goals

This document does not:

- redefine Core Cognition/State/Lifecycle contracts,
- define prompt text,
- finalize Operation catalog v2,
- specify UI chrome beyond the HUD contract,
- force persistence for every message.

---

*Version: 2026.2 — Updated: November 2026*
