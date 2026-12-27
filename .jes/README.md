# JES project runtime

This directory holds project-owned JES runtime artifacts.

- `state/<branch>.json` — persistent Engineering State for the current git branch (URL-encoded name, e.g. `main.json`, `cursor%2Ffoo.json`). Override with `--branch` or `JES_BRANCH` (required in detached-head CI). Non-git projects use `default.json`. Import legacy `state/engineering_state.json` only with `jes state migrate`. Missing branch file: exit 2. Commands: `jes state new --mode <Mode>`, `jes state show`, `jes state validate` (same as `jes check`). No rule requires them. `jes check` and `jes state move` enforce invariant 3 strictly: Build with non-empty `open_questions` must be `blocked` (no minimum-cycle acceptance field; see `../validation/FIELD_NOTES.md`, 2026-11-14 item 6).
- `state/<branch>.history.jsonl` — append-only index beside each branch state file, written by `jes state new` and `jes state move`. `jes state migrate` copies legacy `state/history.jsonl` into the branch file. Each line is a pointer (time, modes, Work Order id, reason, git commit, artifact paths), not file content. Versioned in git, not git-ignored, never the source of truth.

Consuming projects (e.g. SelfMold) may also own:

- `bot/orders/` — Work Order queue for the Agent SDK / Grok Bot integration (`../integrations/agent_sdk/`)

Work Orders are dispatch projections of Engineering State, not a second source of truth. See `../integrations/agent_sdk/templates/work_order.md`.

Cycle identity belongs to the project, not to a specific tool.
- `policy.json` — optional project policy checked by `jes check` against the git diff (see the root `README.md`). Absent file: no policy check.
