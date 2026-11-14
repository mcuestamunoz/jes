# Cursor Policy — Runtime State v0

This policy materializes the state half of `integrations/cursor/RUNTIME.md`.

Portable commands, for any repository, are in the `jes` package:

- `jes state new --mode <Mode>`
- `jes state interpret --message "..." --mode <Mode>` (`--mode` is required; no keyword list)
- `jes state move --mode <Mode> --trigger <type> [--reason text]`
- `jes state show`
- `jes state validate` (same function as `jes check`)

They read `.jes/state/engineering_state.json` in the current directory, or `--state` / `--root`.

`jes state new` and `jes state move` append a pointer line to `.jes/state/history.jsonl`. The file is versioned with the project and is not git-ignored. It helps an engineer or an agent find a refactor, a review, or a document. It is never the source of truth: the code, contracts, Work Orders, and git win if they disagree. `jes state show --history` lists it. `--wo <id>` filters by Work Order id.

`integrations/cursor/runtime/state_tool.py` is the jes-internal scenario runner. It still has `infer_initial_mode` and `looks_like_cycle_intent`. Those lists are not in the package. The script's `move` calls `jes.state.cmd_move`.

Selection and operations are other policies (`operation_selection_v0.md`, `research_v0.md`, `review_v0.md`, `explain_v0.md`, `analyze_v0.md`, `plan_v0.md`, `implement_v0.md`). This policy does not run them.

Core references:

- `docs/02.6_ENGINEERING_STATE.md`
- `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`
- `integrations/cursor/RUNTIME.md`

Dependency: `integrations/cursor/runtime/requirements.txt`.

---

## Mandatory behavior

1. `jes state interpret` does not classify the message. The caller passes `--mode`. The jes-internal scenario script still uses `looks_like_cycle_intent` and prints `NO_CYCLE` for a casual message.
2. The package does not infer a mode from English words.
3. When a cycle is created:
   - create or restore state,
   - keep state invisible by default,
   - show Engineering HUD only when blocked / awaiting approval / user asks / verbose.
4. Persist to `.jes/state/engineering_state.json` only when Lifecycle requires persistence.
5. `interpret`, `move`, and `clear` leave `active_operation` null. Operation scripts set it while they run and clear it before they finish.
6. `validate` (`cmd_validate`) checks the file on disk with `validate_state`. It does not rewrite the file. Legacy `movement_trigger.note` is invalid until a writer saves `reason`.
7. `move` (`cmd_move`) requires a trigger type from the schema (invariant 5) and refuses while `authority_gates` is non-empty. It then runs the same `validate_state` as `jes check` and refuses a move that breaks invariants 2, 3, 7, 8, or 9. What those checks do not decide is recorded in `validation/FIELD_NOTES.md` (2026-11-14).

---

## Cycle Intent heuristic (scenario script only)

`jes state` does not use this list. `state_tool.py` still does, for `validation/scenario_*.md`.

Treat as Cycle Intent when the message has engineering substance and an expected outcome, for example:

- explain / analyze / compare / implement / design / review / refactor / research

Do **not** treat as Cycle Intent:

- greetings,
- thanks,
- one-word acknowledgements,
- casual chat without an engineering objective.

`infer_initial_mode` uses keywords in the intent text. `Explore` is the fallback. The script does not read the repository to choose the mode.

---

## Commands

Any repository, after the package is installed:

```bash
jes state new --mode Explore
jes state interpret --message "Explain how Operation Selection fits into the Core architecture." --mode Explore
jes state show
jes state validate
jes state move --mode Validate --trigger evidence --reason "checked"
```

This repository's scenarios still call `integrations/cursor/runtime/state_tool.py`, including `interpret` without `--mode`. That path is jes-internal.

Install from the repo root: `pip install -e .` or `pip install -r integrations/cursor/runtime/requirements.txt`.

---

## Success criteria for this policy

- [ ] Casual message => no state created
- [ ] Cycle Intent => state created with `execution_status=interpreting`
- [ ] `jes state` requires `--mode` and does not call `infer_initial_mode`
- [ ] Persist/restore works through `.jes/state/engineering_state.json`
- [ ] HUD hidden by default; visible on block/gate/request
- [ ] `state_tool.py` leaves `active_operation` null
- [ ] `validate` prints `VALID` only when `jes.check.validate_state` accepts the file
