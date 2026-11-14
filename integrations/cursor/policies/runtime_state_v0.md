# Cursor Policy — Runtime State v0

This policy materializes the state half of `integrations/cursor/RUNTIME.md`.

It covers `integrations/cursor/runtime/state_tool.py` only:

- Interpretation (`interpret`, `infer_initial_mode`)
- Engineering State create / restore / persist / clear
- `validate` against `src/jes/engineering_state.schema.json` via `jes.check.validate_state`
- Engineering HUD
- Lifecycle `move`

Selection and operations are other policies (`operation_selection_v0.md`, `research_v0.md`, `review_v0.md`, `explain_v0.md`, `analyze_v0.md`, `plan_v0.md`, `implement_v0.md`). This policy does not run them.

Core references:

- `docs/02.6_ENGINEERING_STATE.md`
- `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`
- `integrations/cursor/RUNTIME.md`

Dependency: `integrations/cursor/runtime/requirements.txt`.

---

## Mandatory behavior

1. Detect whether the user message is a **Cycle Intent** with `looks_like_cycle_intent` (keyword heuristic).
2. If it is not a Cycle Intent, do **not** create Engineering State (`NO_CYCLE`).
3. If it is a Cycle Intent:
   - create or restore state,
   - keep state invisible by default,
   - show Engineering HUD only when blocked / awaiting approval / user asks / verbose.
4. Persist to `.jes/state/engineering_state.json` only when Lifecycle requires persistence.
5. `interpret`, `move`, and `clear` leave `active_operation` null. Operation scripts set it while they run and clear it before they finish.
6. `validate` (`cmd_validate`) checks the file on disk with `validate_state`. It does not rewrite the file. Legacy `movement_trigger.note` is invalid until a writer saves `reason`.
7. `move` (`cmd_move`) requires a trigger type from the schema (invariant 5) and refuses while `authority_gates` is non-empty. It then runs the same `validate_state` as `jes check` and refuses a move that breaks invariants 2, 3, 7, 8, or 9. What those checks do not decide is recorded in `validation/FIELD_NOTES.md` (2026-11-14).

---

## Cycle Intent heuristic (v0)

Treat as Cycle Intent when the message has engineering substance and an expected outcome, for example:

- explain / analyze / compare / implement / design / review / refactor / research

Do **not** treat as Cycle Intent:

- greetings,
- thanks,
- one-word acknowledgements,
- casual chat without an engineering objective.

`infer_initial_mode` uses keywords in the intent text. `Explore` is the fallback. The script does not read the repository to choose the mode.

---

## Commands (manual validation)

```bash
# Casual -> NO_CYCLE
python3 integrations/cursor/runtime/state_tool.py interpret --message "hi"

# Cycle -> CREATE
python3 integrations/cursor/runtime/state_tool.py interpret \
  --message "Explain how Operation Selection fits into the Core architecture." \
  --persist

# Show / HUD
python3 integrations/cursor/runtime/state_tool.py show --hud
python3 integrations/cursor/runtime/state_tool.py hud

# Validate / clear / move
python3 integrations/cursor/runtime/state_tool.py validate
python3 integrations/cursor/runtime/state_tool.py clear --status idle
python3 integrations/cursor/runtime/state_tool.py move --mode Validate --trigger evidence --reason "checked"
```

Install the checker dependency first: `pip install -r integrations/cursor/runtime/requirements.txt`.

---

## Success criteria for this policy

- [ ] Casual message => no state created
- [ ] Cycle Intent => state created with `execution_status=interpreting`
- [ ] Initial mode comes from `infer_initial_mode`, not a forced Explore
- [ ] Persist/restore works through `.jes/state/engineering_state.json`
- [ ] HUD hidden by default; visible on block/gate/request
- [ ] `state_tool.py` leaves `active_operation` null
- [ ] `validate` prints `VALID` only when `jes.check.validate_state` accepts the file
