# Field Notes — JES in practice

Evidence from real engineering sessions.  
Source of truth for Phase 3. Interface features must cite notes here (**P9**).

## How to write an entry

Keep it short. One friction → one consequence → one optional idea.

```text
## YYYY-MM-DD

Proyecto:
SelfMold

Problema observado:


Consecuencia:


Idea:

```

## Entries

## 2026-11-14

Proyecto:
JES (coherence review; not an interface request)

Problema observado:
The Cursor reference runtime still does less than `docs/02.6_ENGINEERING_STATE.md` and `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md` describe. The coherence pass aligned the documents with the code. The optional checker added afterwards covers the mechanical slice listed below. Core files `docs/02.5_ENGINEERING_COGNITION.md`, `docs/02.6_ENGINEERING_STATE.md`, `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`, `docs/08_ENGINEERING_OPERATIONS.md`, and `docs/09_OPERATION_SELECTION.md` were not edited.

Consecuencia:
An agent that only reads the old scripts does not get repository-aware interpretation. The optional checker now covers the mechanical part of the state contract. It is still not a rule.

Idea:
Resolved by the optional `jes check` package (`src/jes/check.py`). Not a rule. `rules/documentation_rules.md` still says the project may write its own script.

1. Resolved: `jes state move` (`src/jes/state.py` `cmd_move`) calls `validate_state` before it writes. The scenario `cmd_move` calls that function. The same check covers the mechanical slices of invariants 2, 3, 7, 8, and 9.
2. Decision: state commands travel with the `jes` package (`jes state new`, `interpret`, `move`, `show`, `validate`). `--mode` is required there. The package has no keyword heuristic. Still open inside this repository only: `infer_initial_mode` and `looks_like_cycle_intent` in `integrations/cursor/runtime/state_tool.py` remain so `validation/scenario_*.md` can run. `"explanation"` contains `"plan"` on that script. `advances_cycle_intent` in `operation_selection.py` is still an English substring list. Intent text with `in plain` and without `explain`, `summarize`, or `describe` can leave Explain and Research both coherent (`ambiguous`). Those lists were not deleted.
3. Resolved for `jes check` and `jes state`: they read `.jes/state/engineering_state.json` from the current directory, or `--state` / `--root`. They do not use `parents[3]`. Still open for the jes-internal scripts: `state_tool.py` and the operation scripts (`research.py`, `plan.py`, `implement.py`, and the rest) still resolve this repository with `Path(__file__).parents[3]`. Those scripts are not installed into other repos.
3b. Decision: `jes state new` and `jes state move` append one line to `.jes/state/history.jsonl`. The line stores pointers only (timestamp with offset, from_mode, to_mode, Work Order id, `movement_trigger.reason`, git commit sha or null, and contract/report/tests paths when known). The file is versioned and is not a source of truth. Code, contracts, Work Orders, and git win on conflict. `jes state show --history` lists it. `--wo` filters.
4. Still open: `apply_operation_selection_doc_update` in `integrations/cursor/runtime/implement.py` rewrites only `integrations/cursor/policies/operation_selection_v0.md`. `research.py` and `analyze.py` rank this repo's `docs/` and `integrations/`. `review.py` falls back to `integrations/cursor/RUNTIME.md` and `integrations/cursor/runtime/available_operations.json`.
5. Still open as a drift risk: the `active_operation` enum in `src/jes/engineering_state.schema.json` copies the names under the heading "Operation definitions" in `docs/08_ENGINEERING_OPERATIONS.md`. 02.6 does not point at the schema. If that heading list changes, the schema has to change in the same edit. `test_active_operation_enum_matches_operation_headings` locks the copy.
6. **Decision (Engineer, 2026-11-14): Invariant 3 — strict in `jes check` / `jes state move`.** Core `docs/02.6_ENGINEERING_STATE.md` invariant 3 still describes the minimum-cycle exception in prose; this repository does **not** add a field for blocking questions or for an accepted minimum cycle. Build with any `open_questions` is valid only when `execution_status` is `blocked`. No other snapshot that keeps blocking questions may sit in Build with a non-`blocked` status. When a move to Build is refused because of open questions, the agent asks the Engineer to resolve them, or sets the state to `blocked`, and does not advance. **Revisit only if** a real cycle in an adopting project (Jarvis is first) shows the strict rule fails — that would be a broken cell in `validation/MATRIX.md`, which is what justifies touching the Core.

Not decided by the checker, and not invented: invariant 4 (who closed Decide). Invariant 5 is enforced on the move action, not on a snapshot whose trigger is still null. **Invariant 3 (minimum-cycle field): decided 2026-11-14 — item 6 above** (was: no field, so Build with `open_questions` must be `blocked`; now an explicit Engineer decision with the same enforcement). Invariant 9 does not check that `required_artifacts` text is satisfied. Invariant 10's extra keys are rejected by the schema; copying a sentence from `docs/02.5_ENGINEERING_COGNITION.md` into a string is not detected. Invariant 2 has no pair for Validate, Document, or Refactor.

`docs/02.6_ENGINEERING_STATE.md` still does not name a file path (storage format is a non-goal there). The reference path `.jes/state/engineering_state.json` is stated in `.jes/README.md` and the root README. 02.6 was not edited to require that file.

Decisions made here, not left open: 14 reserved files under `rules/`, `workflows/`, `prompts/`, and `templates/` carry a one-line reservation and a link to the owner, instead of invented text or deletion. 5 directories, `integrations/cursor/commands/`, `prompts/`, `rules/`, `skills/`, and `subagents/`, stay empty. The Cursor docs now say so. `active_operation` uses the full operation set from 08, not the smaller Cursor catalog.

## 2026-11-01

Proyecto:
JES (integration scaffold) / target consumer Jarvis

Problema observado:
Cursor materializes ops inside an IDE session well (v1.3), but does not own between-session cycle continuity. Without an orchestrator, the Engineer re-pastes roadmap / intent by hand; Bot memory would violate P7 if used as SoT. Risk of inventing a parallel “bot methodology” beside Core.

Consecuencia:
Need a second **integration** (not Core growth): Agent SDK / Grok Bot as orchestrator that reads project Work Orders, maps them to Engineering State, runs Selection → ops (Implement via Cloud Agent), and stops on `authority_gates`. Cursor stays IDE/review. Product boards stay in the project — not in JES Core.

Idea:
Scaffold `integrations/agent_sdk/` (FOUNDATION, OPERATING_MODEL, WO template). WOs live in each project under `.jes/bot/orders/` as projections of `02.6`, never as a third board. Runtime/policies only after a real WO loop proves the gap in practice (P9).

## 2026-10-28

Proyecto:
Jarvis

Problema observado:
`.jes/state/engineering_state.json` left Core enums. `execution_status` and `current_mode` became free-text Buy labels (`ic_ready_fix_m`, `implementation`, `reviewed_pass_with_notes_aud_v`, …). Non-Core fields (`closed_this_turn`) appeared. `scope`, `active_operation`, and `coherence_checklist` stayed frozen across many Buys while only intent/status were rewritten. Board + cola were the real SoT; state was decorative and stale.

Consecuencia:
A session that resumes from state (P7) would reconstruct the wrong Buy, wrong scope, and wrong gates. Contradictory state should be `blocked` (02.6 invariant 7); in practice agents ignored the file. Two sources of truth for one cycle.

Idea:
Keep Core enums only (`02.6`). Put Buy id in `cycle_intent` / `movement_trigger.reason`, not in status strings. `active_operation` = one Core op or null. Drop fields not in `02.6`. Do not duplicate the board (`IMPLEMENTATION_TASKS.md` / cola). Every Buy close must rewrite the full live field set, or clear to idle/`closed`. Engineer Interface later: compact HUD of intent + mode + status + open gates — not a parallel workflow vocabulary.
