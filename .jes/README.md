# JES project runtime

This directory holds project-owned JES runtime artifacts.

- `state/engineering_state.json` — persistent Engineering State snapshot when Lifecycle requires persistence. From the project directory: `jes state new --mode <Mode>`, `jes state show`, `jes state validate` (same as `jes check`). No rule requires them. The commands use this directory, not the location of the `jes` package. `jes check` and `jes state move` enforce invariant 3 strictly: Build with non-empty `open_questions` must be `blocked` (no minimum-cycle acceptance field; see `../validation/FIELD_NOTES.md`, 2026-11-14 item 6).
- `state/history.jsonl` — append-only index written by `jes state new` and `jes state move`. Each line is a pointer (time, modes, Work Order id, reason, git commit, artifact paths), not the content of those files. It is versioned in git and must not be git-ignored. It helps people and agents find refactors, reviews, and documentation. It is never the source of truth. The code, contracts, Work Orders, and git win if they disagree with a line. `jes state show --history` lists it.

Consuming projects (e.g. Jarvis) may also own:

- `bot/orders/` — Work Order queue for the Agent SDK / Grok Bot integration (`../integrations/agent_sdk/`)

Work Orders are dispatch projections of Engineering State, not a second source of truth. See `../integrations/agent_sdk/templates/work_order.md`.

Cycle identity belongs to the project, not to a specific tool.
