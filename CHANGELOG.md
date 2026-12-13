# Changelog

All notable changes to the JARVIS Engineering System (JES) are documented in this file.

## Unreleased

## v1.7.0 — 2026-12-13

### Added

- `.jes/policy.json` option `require_state_before_code` (default `false`): `jes check` inspects `<base>..HEAD` and fails with `POLICY` when a commit with changes outside `.jes/` precedes the first commit that touches the branch state file. A single commit (or squash) that carries both passes.
- `.jes/policy.json` option `require_state` (default `true`): with `false`, `jes check` evaluates the policy diff rules and `required_commands` even when the branch has no `.jes/state/<branch>.json`. An existing state file is still validated.
- `jes init [--root] [--with-policy]` (idempotent): creates `.jes/` and `.jes/.gitignore` ignoring `artifacts/`; `--with-policy` adds a minimal `.jes/policy.json` if none exists. Tracked files are never removed.
- `jes prune [--dry-run | --apply [--delete]]`: lists (default), archives to `.jes/state/archive/`, or deletes `.jes/state/<branch>.json` and `.history.jsonl` files whose branch is not a local or `origin/` ref. `main`, `default`, `detached-*` and `archive/` are never touched. New module `src/jes/hygiene.py`.

- `jes run -- <command...>` — run a command without a shell, forward its output and exit code, and append a `mechanical_evidence` line (`command`, `exit_code`, `output_sha256`, `git_commit`, `dirty`, UTC `timestamp`) to the branch history. New module `src/jes/evidence_log.py`.
- `.jes/policy.json` field `required_commands` (command strings or `{ name?, command }`): `jes check` fails with `POLICY` unless each has a `jes run` record with exit 0, clean tree and `git_commit == HEAD` (commits touching only `.jes/state/` do not invalidate it).
- `jes check --strict` — also re-runs every `required_commands` entry live and fails if any exits non-zero.
- `integrations/ci/jes-check.yml` — official CI template with `fetch-depth: 0`, explicit install, `JES_BRANCH` and `jes check --strict`, and no `continue-on-error`.

### Changed

- A policy that only declares `required_commands` no longer needs a resolvable git base.

### Added

- Optional `.jes/policy.json` (schema `policy.schema.json`, module `jes.policy`) evaluated by `jes check` on `git diff <base>...HEAD`: `frozen` (`strict` / `delta_le_zero`), `max_lines`, `forbidden_patterns` (added lines only) and `scope_globs`. Violations print `POLICY` and exit 1. Without the file, `jes check` is unchanged. Base: `JES_BASE`, policy `base`, `origin/main`, then `main`; no merge-base fails with a `fetch-depth: 0` hint.

### Requirements

- **Python:** >= 3.11 (`pyproject.toml` `requires-python`).

## v1.6.1 — 2026-11-17

### Added

- Optional `.jes/evidence.json`. When the file is absent, `jes check` is unchanged. When it is present, each matching proof is compared with the commit that last changed the branch state file. A newer proof exits 1 and prints the mode and `jes state move --mode <Mode> --trigger evidence --reason "<proof>"`. Check does not write the mode. The same commit, or any later state commit, passes. On one commit, the last matching rule wins. Branch `main` is not compared.

### Requirements

- **Python:** >= 3.11 (`pyproject.toml` `requires-python`).

## v1.6.0 — 2026-11-14

### Added

- `jes state close --reason "..." [--into main]` — close the current branch cycle, append auditable history on the branch and on the target branch (default `main`), and atomically move live `.json` / `.history.jsonl` into `.jes/state/archive/` as `<branch>.<UTC-compact>.json` and matching `.history.jsonl` (reused branch names can close again). Validates and checks archive destinations before writing; rolls back on archive failure. Refuses on `main`, when the target branch state file is missing, or when invariants forbid `closed`.
- `jes state rename <old> <new>` — atomically rename per-branch state and history files when a git branch is renamed. Refuses when the target state or target history file already exists.
- `jes gate list` — print `authority_gates` for the current branch state file.
- `jes gate clear <gate> --reason "..."` — remove one gate with auditable history (timestamp, reason, actor when available). Refuses unknown gates and moves that would break invariants.
- `jes check` — prints an unambiguous `WARNING: orphan state file ...` when a live per-branch state file has no matching local or remote git branch (skipped in non-git trees; warnings do not change the exit code).

### Changed

- `README.md` documents the new commands, `jes gate clear` as the supported way to clear gates before `jes state move`, and archive layout under `.jes/state/archive/`.
- Archived state paths are refused as live by `jes state` and `jes gate` readers.

### Requirements

- **Python:** >= 3.11 (`pyproject.toml` `requires-python`; consumers on 3.10 failed to install).

## v1.5.0 — 2026-11-14

### Requirements

- **Python:** >= 3.11 (`pyproject.toml` `requires-python`; consumers on 3.10 failed to install).

### Breaking changes

- **Per-branch Engineering State (adopters):** live state is `.jes/state/<branch>.json` with matching `.history.jsonl` (URL-encoded branch names). `jes check` / `jes state` no longer read legacy `.jes/state/engineering_state.json`; use `jes state migrate` once to copy legacy state and history into the current branch files. Detached HEAD resolves to `detached-<short-sha>` unless you pass `--branch` or set **`JES_BRANCH`** (required in CI). Missing branch file exits 2. Cursor runtime scripts and `state_tool.py` use the same resolution.

### Added

- `jes state migrate` — copy legacy `engineering_state.json` and `history.jsonl` into the current branch files without deleting the legacy files.

### Notes

- **Docs:** root `README.md` — adoption friction from Jarvis first use: venv/`pip install --user` PATH, `python -m jes` unsupported, `AGENTS.md` template (per-branch `.jes/state/<branch>.json`, `JES_BRANCH` in CI), `jes state interpret` (`--mode`, `--message`, `--no-persist`, RESTORE/CONFLICT), and `authority_gates` refusal on `jes state move` (no CLI clear path; Engineer edits the branch state file).
- Document Engineer decision (2026-11-14): invariant 3 stays strict in `jes check` / `jes state move` with no minimum-cycle acceptance field; recorded in `validation/FIELD_NOTES.md`. Core `docs/02.6` unchanged.
- Recommended install pin: **@v1.5.0**.

## v1.4.0 — 2026-11-14

### Added

- `integrations/agent_sdk/` scaffold (v0): `FOUNDATION.md`, `OPERATING_MODEL.md`, WO template
- Field Note 2026-11-01 justifying orchestrator integration (P9); Cursor remains the validated IDE path
- HARD RULE `integrations/agent_sdk/rules/git_promotion_v0.md`: one branch `jes-bot/<WO-id>-<slug>` → PR → Engineer ★ merge → `main`; bot never merges/tags/deploys
- `integrations/cursor/runtime/requirements.txt`: installs the optional `jes` package declared in `pyproject.toml`

### Changed

- `state_tool.py` `validate_state` is `jes.check.validate_state`. `cmd_validate` and `jes check` call `check_path`. `validate_basic` is gone.
- `active_operation` in `src/jes/engineering_state.schema.json` is the operation set named under "Operation definitions" in `docs/08_ENGINEERING_OPERATIONS.md` (08 itself was not edited). The schema file lives only in the package.
- Optional commands `jes check` and `jes state` (package version 1.4.0, tag `v1.4.0`). They read `.jes/state/engineering_state.json` from the current directory (`--state` / `--root` override). `jes state new` and `jes state interpret` require `--mode` and do not use an English keyword list. `jes state validate` is `jes check`. `jes state move` uses the same checks as before, including invariant 5 and `movement_trigger.reason` (`--note` is a read/flag alias). Exit 0 is valid, 1 is an invalid state, and 2 is a refused move, a missing or unreadable file, or a bad invocation. No rule requires the commands.
- `integrations/cursor/runtime/state_tool.py` remains a jes-internal scenario runner (keyword `interpret`, this repo's state path). Operation scripts in that directory are reference implementations and are not part of the installed package.
- `jes state new` and `jes state move` append one pointer line to `.jes/state/history.jsonl`. The file is versioned (not git-ignored) and is not a source of truth. `jes state show --history` lists it, with optional `--wo`.
- Cursor runtime docs (`RUNTIME.md`, `policies/runtime_state_v0.md`, `policies/operation_selection_v0.md`, integration README and operating model) now describe the scripts that exist. Empty `commands/`, `prompts/`, `rules/`, `skills/`, and `subagents/` are marked reserved.
- 14 reserved files under `rules/`, `workflows/`, `prompts/`, and `templates/` point at the document that owns that topic. They do not add rules or workflows. 5 directories under `integrations/cursor/` (`commands/`, `prompts/`, `rules/`, `skills/`, `subagents/`) stay empty.
- Version dates on `SYSTEM_DEFINITION.md`, `docs/03_WORKFLOW.md`, `docs/04_ROLES.md`, and `docs/05_RULES.md` follow their November text (PR #7). The version number stays 2026.2.
- Root `README.md` tells a new project how to read JES, pin `v1.4.0`, keep `.jes/state/engineering_state.json`, and close a cycle. It states the limits: no shipped `AGENTS.md`, no blank state template, no CI workflow file, and the Agent SDK runtime is not in this repository.

### Notes

- No Core contract changes (`docs/02.5`, `02.6`, `02.7`, `08`, `09` untouched). Project-owned `.jes/bot/orders/` is documented for consumers (e.g. Jarvis), not created under JES Core `.jes/`.
- `jes check` is optional. `rules/documentation_rules.md` still says the project writes the check script. Install pin: tag `v1.4.0`.
- Open limits of the reference runtime: `validation/FIELD_NOTES.md`, heading 2026-11-14.

## v1.3 — 2026-08-05

**JES v1.3 — First Incremental Implementation Validation**

Demonstrates that the v1.2 Core can be materialized end-to-end in Cursor without modifying Core contracts.  
Validation level changed; product nature did not (still one integration). **v2.0** is reserved for multi-integration portability (P6 proven).

### Version lineage

```text
v1.0  Foundation
v1.1  Architecture refinement
v1.2  Execution model (Cognition + State + Selection)
v1.3  First implementation validation   ← this release
v2.0  (future) Core validated across independent integrations
```

### Added (Cursor materialization)

- Cursor Runtime v0 (Interpretation, Engineering State persist/restore, HUD, Lifecycle `move`)
- Operation Selection v0 (integration-declared Available Operations)
- Operations: Research, Review, Explain, Analyze, Plan, Implement
- Validation scenarios `001`–`010` and architectural validation matrix
- Core maintenance policy (`validation/CORE_MAINTENANCE.md`)
- Project-owned `.jes/state/` and `.jes/artifacts/`

### Validated

- Knowledge and transformation Operations against Core without Core edits
- Implement criterion: mutate only what the Execution Plan authorizes within scope
- Positioning: *JES is an engineering system validated by incremental implementation*

### Governance

- Core enters **maintenance mode**
- Core changes only if an Operation cannot honor the contract, or a later second integration falsifies tool-agnosticism

### Explicitly out of scope for v1.3

- Designing the Engineer Interface up front (Phase 3 discovers it via Jarvis practice + Field Notes)
- Second integration / empirical P6
- Large Operation catalog expansion

Evidence: `validation/MILESTONE_v13_first_implementation_validation.md`, `validation/MATRIX.md`

## v1.2 — 2026-07-31

Executable engineering core: cognition, live state, lifecycle, and operation selection.

### Added

- Engineering Cognition (`docs/02.5_ENGINEERING_COGNITION.md`)
- Engineering State contract (`docs/02.6_ENGINEERING_STATE.md`)
- Engineering State Lifecycle (`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`)
- Operation Selection (`docs/09_OPERATION_SELECTION.md`)
- Cursor Runtime contract sketch (`integrations/cursor/RUNTIME.md`)
- Core vs integration belonging criterion in Architecture / Cursor Foundation

### Changed

- Core pipeline now reads:
  - Principles → Architecture → Cognition → State → Lifecycle → Workflow → Operations → Selection → Integration Runtime
- Cursor Operating Model references Core State/Lifecycle/Selection contracts
- Integrations declare Available Operations; Selection chooses among them
- Documentation treated as consequence of Communicate (not a cognitive mode)

### Discipline

- Do not modify Core unless a real implementation demonstrates a Core limitation.

## v1.1 — 2026-07-28

Architecture refinement that separates methodology from tool implementation while preserving v1.0 principles.

### Added

- Engineering Operations as a JES Core concept (`docs/08_ENGINEERING_OPERATIONS.md`)
- Cursor integration foundation contract (`integrations/cursor/FOUNDATION.md`)
- Cursor operating model (`integrations/cursor/OPERATING_MODEL.md`)
- Cursor integration skeleton (`rules/`, `prompts/`, `commands/`, `skills/`, `subagents/`)

### Changed

- Integration architecture now follows:
  - JES Core → Engineering Operations → Integration Layer → Tool Runtime
- `docs/06_INTEGRATIONS.md` aligned with Intent → Operation Selection → Engineering Operation → Execution
- `docs/02_ARCHITECTURE.md` updated to include the Engineering Operations layer
- `SYSTEM_DEFINITION.md` workflow diagram made tool-agnostic
- Core documentation rewritten in English for consistency

### Removed

- Tool-specific engineering concepts from Core methodology
- Legacy `JES.md` (duplicated `README.md` / `SYSTEM_DEFINITION.md`)
- Misplaced foundation document under Cursor `rules/`

## v1.0 — 2026-07

Foundational specification.

### Added

- System Definition
- Principles
- Architecture
- Workflow
- Roles
- Rules
- Integrations
- Ecosystem
