# JARVIS Engineering System (JES)

> **JES is an engineering system validated by incremental implementation.**

A tool-independent engineering methodology for human–AI collaborative software development.

---

## What JES defines

- **Principles** — the values that govern all engineering decisions
- **Architecture** — how the system is structured
- **Engineering Cognition** — how the engineer navigates work intentions
- **Engineering State** — live representation of an engineering cycle in progress
- **State Lifecycle** — how Engineering State is created, evolved, persisted, and ended
- **Roles** — who is responsible for what
- **Workflow** — how engineering cycles are closed and validated
- **Rules** — the constraints that apply within those cycles
- **Ecosystem** — the capabilities required and how tools provide them
- **Engineering Operations** — tool-agnostic units of engineering work
- **Operation Selection** — how to choose the next coherent available operation

---

## What JES does not define

JES does not define software.  
JES defines how engineering is performed.

---

## How to use JES

JES is the methodology. A project keeps its own code and links here. It does not copy these documents into its tree.

### What to read, in this order

Each document owns its facts. This list does not restate them.

1. [`SYSTEM_DEFINITION.md`](SYSTEM_DEFINITION.md) — what JES is, and what it refuses to do.
2. [`docs/01_PRINCIPLES.md`](docs/01_PRINCIPLES.md) — the nine principles.
3. [`docs/02_ARCHITECTURE.md`](docs/02_ARCHITECTURE.md) — how the layers fit.
4. [`docs/04_ROLES.md`](docs/04_ROLES.md) — who decides.
5. [`docs/02.5_ENGINEERING_COGNITION.md`](docs/02.5_ENGINEERING_COGNITION.md) — what a mode means.
6. [`docs/02.6_ENGINEERING_STATE.md`](docs/02.6_ENGINEERING_STATE.md) — the live cycle record.
7. [`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`](docs/02.7_ENGINEERING_STATE_LIFECYCLE.md) — when that record is created, saved, and ended.
8. [`docs/03_WORKFLOW.md`](docs/03_WORKFLOW.md) — how a cycle is closed.
9. [`docs/05_RULES.md`](docs/05_RULES.md) and [`rules/documentation_rules.md`](rules/documentation_rules.md) — the constraints, including when documentation matches the code.
10. [`docs/08_ENGINEERING_OPERATIONS.md`](docs/08_ENGINEERING_OPERATIONS.md) and [`docs/09_OPERATION_SELECTION.md`](docs/09_OPERATION_SELECTION.md) — the operation set, and how the next one is chosen.
11. [`integrations/README.md`](integrations/README.md), then the integration you use: [`integrations/cursor/README.md`](integrations/cursor/README.md) or [`integrations/agent_sdk/README.md`](integrations/agent_sdk/README.md).

### Adopt JES in a repository

**Pin a version.** Record this block in the project file that already holds methodology notes. JES does not name that file.

```yaml
engineering:
  methodology:
    name: JES
    version: "1.6.1"
```

Pin **v1.6.1** (`"1.6"` / `1.6.1`, install `git+https://github.com/mcuestamunoz/jes@v1.6.1`). That tag is the current release and the recommended pin on **main**. **v1.6.1** adds an optional `.jes/evidence.json` check: a newer proof fails `jes check` and prints the confirmation command. It does not write the mode. **v1.6.0** adds cycle close/archive, gate list/clear, state rename, and orphan warnings on `jes check`. **v1.5.0** added per-branch state (breaking for adopters on legacy `engineering_state.json` — run `jes state migrate`; set `JES_BRANCH` in CI). Earlier: `v1.4.0` optional `jes check` / `jes state`; `v1.3` first Cursor implementation validation; `v2.0` reserved for multi-integration portability.

**Python:** the package requires **Python ≥ 3.11** (`pyproject.toml`). There is no `jes --version`; use `pip show jes` or `python3 -c "import jes; print(jes.__version__)"`.

**Install (recommended).** Use a virtual environment so the `jes` console script stays on your PATH:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install "git+https://github.com/mcuestamunoz/jes@v1.6.1"
```

If you use `pip install --user`, executables land in `~/.local/bin`; that directory must be on your PATH or the shell will not find `jes`. The package declares only the `jes` entry point (`pyproject.toml`); **`python -m jes` is not supported** (there is no `jes.__main__`).

**Keep cycle state in the project.** [`.jes/README.md`](.jes/README.md) is the owner of that folder. When a cycle must outlive the session ([`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`](docs/02.7_ENGINEERING_STATE_LIFECYCLE.md)), each git branch gets its own snapshot: `.jes/state/<branch>.json` (branch name URL-encoded, e.g. `main.json` or `cursor%2Ffeature.json`). Non-git checkouts use `default.json`. Upgrading from `.jes/state/engineering_state.json` is explicit: `jes state migrate` (reads do not use the legacy file). The fields are [`docs/02.6_ENGINEERING_STATE.md`](docs/02.6_ENGINEERING_STATE.md). `docs/02.6` does not require a file; `jes state` and `jes check` resolve the path from the current directory. Create the file with an explicit mode (no keyword guess):

```bash
jes state new --mode Explore
```

**Give agents one entry point.** JES does not ship an `AGENTS.md` or a Cursor rule for other repositories. [`integrations/cursor/rules/`](integrations/cursor/rules/) is reserved and empty. In the project, add a short file (for example `AGENTS.md`, or a Cursor rule if you use Cursor) that links this reading list, the per-branch state path for the current git branch (`.jes/state/<branch>.json`), and the Work Order template if you use one. In CI the checkout is often detached: set `JES_BRANCH` to the branch under test (GitHub Actions: `JES_BRANCH: ${{ github.head_ref || github.ref_name }}`) and the same value in the `AGENTS.md` blurb if agents run there. Do not paste Core text into that file.

**Template paragraph for `AGENTS.md` (paste and adjust):**

```markdown
This project uses JES (version pinned in methodology notes). Read the JES README adoption list before changing engineering state. Live cycle state is `.jes/state/<branch>.json` for the current git branch (set `JES_BRANCH` in CI). Start or resume a cycle with `jes state interpret --mode <Mode> --message "..."`; add `--no-persist` to preview without writing. If `jes state move` exits 2 with `REFUSED: authority_gates pending`, stop: do not force the move and do not edit the state JSON — report each gate string to the Engineer. After the Engineer clears each gate with `jes gate clear <gate> --reason "..."` (or clears the list in the file when no CLI is used), retry the move with `jes state move --mode ... --trigger <type> [--reason text]`. Run `jes check` when your workflow requires it.
```

**Work Orders, when you dispatch work.** Copy [`integrations/agent_sdk/templates/work_order.md`](integrations/agent_sdk/templates/work_order.md) into `<project>/.jes/bot/orders/<id>.md`. The template says how it maps to Engineering State. The Agent SDK runtime is not in this repository: [`integrations/agent_sdk/README.md`](integrations/agent_sdk/README.md) points at a separate project and says it is not deployed. The template is usable without that runtime.

**Optional check in CI.** No rule requires `jes check` ([`docs/05_RULES.md`](docs/05_RULES.md) `R-INT-1`; [`rules/documentation_rules.md`](rules/documentation_rules.md) says the project may write its own script). JES does not ship a workflow file.

```bash
pip install "git+https://github.com/mcuestamunoz/jes@v1.6.1"
jes check
```

Default path: `.jes/state/<branch>.json` from git (or `default.json` / `JES_BRANCH` / `--branch`). `--state` selects another file. Missing file exits 2 with a hint to run `jes state new` or `jes state migrate`. `jes state migrate` is the only command that reads legacy `engineering_state.json`. Exit 0 is valid, 1 is an invalid state, a newer proof, or a policy violation, and 2 is a refused move, a missing or unreadable file, or a bad invocation.

**CI / detached HEAD:** git checkout in CI is usually detached. Set `JES_BRANCH` (or pass `jes --branch`) so state resolves to the PR branch, not `detached-<sha>`:

```yaml
env:
  JES_BRANCH: ${{ github.head_ref || github.ref_name }}
```

**Validation entry points:** `jes check` and `jes state validate` call `jes.check.check_path`, which reads the file, prints `VALID` / `INVALID` / `ERROR`, and sets the exit code. **Pure check logic:** `jes.check.validate_state` (schema first, then invariants). **Schema:** a single file, [`src/jes/engineering_state.schema.json`](src/jes/engineering_state.schema.json) (package data beside `jes.check`).

**Atomic writes:** `jes state new`, `interpret` (when persisting), and `move` call `jes.state.write_state`: JSON is written to a temp file in the same directory, flushed and `fsync`’d, then committed with `os.replace`. History is appended only after that write succeeds, so a failed replace leaves the previous state and the previous branch `history.jsonl` unchanged. See [`integrations/cursor/RUNTIME.md`](integrations/cursor/RUNTIME.md). Invariant 3 is strict: `open_questions` with `current_mode` Build requires `execution_status` `blocked`; there is no field for a minimum-cycle acceptance ([`validation/FIELD_NOTES.md`](validation/FIELD_NOTES.md), Engineer decision 2026-11-14).

### Start a cycle, and close it

The Engineer states a Cycle Intent. What counts as one, and when state is created or restored, is [`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`](docs/02.7_ENGINEERING_STATE_LIFECYCLE.md). The Engineer does not have to name an operation.

The phases, including Documentation and Completion, and the shorter minimum cycle, are [`docs/03_WORKFLOW.md`](docs/03_WORKFLOW.md):

```text
Intent -> Analysis -> Design -> Plan -> Implementation -> Validation -> Documentation -> Completion
```

Completion is the Engineer's ([`docs/04_ROLES.md`](docs/04_ROLES.md)). Do not mark a Work Order done until its Closure checklist holds. The checklist is in the Work Order template. The rule it applies is [`rules/documentation_rules.md`](rules/documentation_rules.md) (`R-ENG-1` in [`docs/05_RULES.md`](docs/05_RULES.md)).

### Language of intents

`jes state` works in any repository after the package is installed. It does not guess the mode from English words. `--mode` is required on `new` and `interpret` (`jes state interpret --help`).

```bash
jes state interpret --message "Explain how the planner works." --mode Explore
jes state move --mode Plan --trigger objective --reason "Scope is bounded"
jes state show
jes state validate
jes state close --reason "PR merged" --into main
jes state rename feature/old feature/new
jes gate list
jes gate clear "Engineer merge" --reason "Approved after review"
```

#### `jes state interpret` (`--mode` and `--message`)

Both flags are required. Preview without persisting:

```bash
jes state interpret --message "Map auth boundaries for the API." --mode Analyze --no-persist
```

With `--no-persist`, the command prints `CREATE_SESSION`, the HUD when applicable, and the JSON snapshot; it does not write the per-branch state file (`.jes/state/<branch>.json`).

When a live cycle already has `cycle_intent` set (`src/jes/state.py` `cmd_interpret`):

| Printed | Exit | Meaning |
| --- | --- | --- |
| `RESTORE` | 0 | `--message` matches the live `cycle_intent` (case-insensitive). The existing state is reprinted; no new cycle is created. |
| `CONFLICT` | 2 | A live cycle exists with a different `cycle_intent`. The HUD and JSON of the current cycle are printed; align with the Engineer on one intent or end the cycle before starting another. |

When there is no conflicting live cycle, interpret builds initial state for `--mode` and, unless `--no-persist`, writes the file (`CREATE_PERSISTED`).

#### Authority gates and `jes state move`

`authority_gates` lists decisions that need Engineer approval ([`docs/02.6_ENGINEERING_STATE.md`](docs/02.6_ENGINEERING_STATE.md)). Integrations and Work Orders may populate it when setting `awaiting_approval`.

Before any transition, `jes state move` (`cmd_move`) refuses if that list is non-empty:

```text
REFUSED: authority_gates pending
```

Exit code is **2** (refusal, not an invalid schema).

**Agent:** stop; do not use undocumented flags; do not edit the branch state JSON to clear gates; report each pending gate string to the Engineer and wait.

**Clearing gates with the CLI:** `jes gate list` prints pending gates. `jes gate clear <gate> --reason "..."` removes exactly one gate, appends auditable history, and refuses unknown gates or clears that would break invariants (exit **2**). The Engineer may still edit `.jes/state/<branch>.json` when workflow requires it. `jes check` rejects `execution_status: closed` while gates remain (invariant 9).

**Closing a branch cycle:** `jes state close --reason "..." [--into main]` marks the branch cycle `closed`, appends history on the branch and on the target branch (default `main`), and atomically moves live files to `.jes/state/archive/` as `<branch>.<UTC-compact>.json` and matching `.history.jsonl` (so the same git branch name can close again). Closure validates and checks archive paths before any write, and rolls back if archiving fails. Refuses on `main`, when the target state file is missing, or when closure would break invariants. Archived files are not read as live.

**Renaming git branches:** `jes state rename <old> <new>` moves the matching state and history files atomically when the git branch is renamed. Refuses when the target state or history file already exists.

**Orphan state:** when git is available, `jes check` prints `WARNING: orphan state file ...` for a live `.jes/state/<branch>.json` whose branch no longer exists locally or on `origin` (exit **0** unless other problems).

**Evidence:** optional `.jes/evidence.json` lists `{ "glob", "mode" }` rules, early phase first. `jes check` fails when a matching file is newer than the branch state file and prints `jes state move --mode <Mode> --trigger evidence --reason "<file>"`. It does not write state. No manifest means no evidence check. Branch `main` is skipped.

**Policy (opt-in, unreleased):** optional `.jes/policy.json` turns repo invariants into `jes check` failures on the real diff `git diff <base>...HEAD` (committed changes only; commit before checking). No file means no policy check and no behavior change; a project adopts it voluntarily (`R-INT-1`). The schema is closed ([`src/jes/policy.schema.json`](src/jes/policy.schema.json)); an invalid file fails the check. Violations print `POLICY` and exit 1. State errors (`INVALID`) and stale evidence (`STALE`) are reported first.

```json
{
  "version": "1",
  "base": "origin/main",
  "frozen": [
    { "glob": "src/orchestrator.py", "mode": "delta_le_zero" },
    { "glob": "docs/adr/**" }
  ],
  "max_lines": [{ "glob": "src/**/*.py", "max": 400 }],
  "forbidden_patterns": [
    { "glob": "src/**/*.py", "regex": "\\bprint\\(", "message": "use logging" }
  ],
  "scope_globs": ["src/**", "tests/**"]
}
```

- `frozen`: `strict` (default) rejects any change to a matching file, deletion included; `delta_le_zero` rejects files whose added lines exceed deleted lines across the diff.
- `max_lines`: rejects touched or new files whose line count at `HEAD` exceeds `max`.
- `forbidden_patterns`: `regex` (Python `re.search`) is tested on added lines only, so existing code is not reported.
- `scope_globs`: every changed file outside `.jes/` must match one glob (an empty list allows no code change). Globs: `**` crosses directories, `*` and `?` stay within one path segment.
- Base: the merge-base of `HEAD` with, in order, `JES_BASE`, policy `base`, `origin/main`, local `main`. Setting `JES_BASE` or `base` disables the defaults. If no merge-base exists (no such ref, or a shallow clone) the check fails with a message; it never passes silently. In GitHub Actions use `actions/checkout` with `fetch-depth: 0`. Without an `origin`, the local `main` is the fallback, so run it from a feature branch. Uncommitted and untracked files are not part of the diff.

**`require_state_before_code` (policy field, optional, default `false`):** with `true`, `jes check` reads the commits of `<base>..HEAD` and requires the first commit that touches `.jes/state/<branch>.json` to come before, or be the same commit as, the first commit that touches a file outside `.jes/`. A code commit earlier than the state file, or code committed with no commit ever adding the state file, prints `POLICY` and exits 1. Limitation: a single-commit branch or a squash cannot show ordering, so a commit carrying both state and code passes; the rule only catches branches whose history still has separate commits. Merge commits carry no file list and are ignored.

**`require_state` (policy field, optional, default `true`):** set `"require_state": false` for short-lived PR branches that should not commit a state file. A missing `.jes/state/<branch>.json` is then not an error: `jes check` still validates the policy on the diff and the `required_commands` evidence (the history is read next to the would-be state path). If the state file exists it is validated as usual. Without the field nothing changes (a missing file exits 2).

**Repository hygiene:**

- `jes init [--root DIR] [--with-policy]` creates `.jes/` and `.jes/.gitignore` containing `artifacts/` (so ephemeral reports stay out of `main`). It is idempotent, preserves existing `.gitignore` lines, never untracks or deletes files (files already tracked stay tracked), and with `--with-policy` writes `{"version": "1", "require_state": true}` only if `.jes/policy.json` does not exist.
- `jes prune [--root DIR] [--dry-run | --apply [--delete]]` finds `.jes/state/<branch>.json` and `<branch>.history.jsonl` whose branch is not a local or `origin/` ref (no network access). Default and `--dry-run` only list. `--apply` moves them to `.jes/state/archive/` (existing names get a timestamp prefix); `--apply --delete` removes them. `main`, `default`, `detached-*` and `archive/` are never pruned; `--delete` without `--apply` exits 2.

**Mechanical evidence (`jes run`, opt-in, unreleased):** `jes run -- <command> [args...]` runs the real command (no shell; arguments are passed as a list), forwards its stdout, stderr and exit code, and appends one `mechanical_evidence` line to `.jes/state/<branch>.history.jsonl` with `command`, `exit_code`, `output_sha256` (stdout then stderr), `git_commit` (`HEAD`), `dirty` and a UTC `timestamp`. Existing history lines and readers are unaffected. `dirty` comes from `git status --porcelain` and ignores `.jes/`, because `jes run` writes its own history there.

**`required_commands` (policy field, optional):** a list of command strings or `{ "name": "...", "command": "..." }` rules in `.jes/policy.json`.

```json
{ "version": "1", "required_commands": ["python -m unittest discover -s tests", { "name": "lint", "command": "ruff check ." }] }
```

`jes check` requires, for each command, that its latest `jes run` record has `exit_code == 0`, `dirty == false` and `git_commit == HEAD`. A missing, failed, dirty or outdated record prints `POLICY` and exits 1. A later commit that only touches `.jes/state/` (committing the history itself) does not invalidate the record; any other commit does, so rerun `jes run`. Without `required_commands`, or without `.jes/policy.json`, nothing changes.

**`jes check --strict`:** the normal check (state, evidence, policy), plus a live re-run of every `required_commands` entry in the project root; any non-zero exit fails with `POLICY` and exit 1. Nothing is recorded, and local `jes run` records are not trusted. Use it in CI on a clean runner.

**CI template:** [`integrations/ci/jes-check.yml`](integrations/ci/jes-check.yml) is the official GitHub Actions workflow: `actions/checkout@v4` with `fetch-depth: 0`, an explicit `jes` install, `JES_BRANCH: ${{ github.head_ref || github.ref_name }}`, and `jes check --strict`. It has no `continue-on-error`: a failed install or token fails the job red instead of passing silently.

`jes state validate` is the same check as `jes check` (both use `check_path`).

`jes state show` loads the file through `read_state`, which maps legacy `movement_trigger.note` to `reason` in printed JSON only; it does not rewrite the file. `jes check` and `jes state validate` read the file as stored and reject a snapshot that still has `note` until a writer persists `reason`.

Optional flags on `jes state` subcommands (from `jes state <subcommand> --help`):

| Flag | `new` | `interpret` | `move` |
| --- | --- | --- | --- |
| `--intent` | optional Cycle Intent | — | optional Cycle Intent update |
| `--scope` | yes | yes | — |
| `--wo` | history pointer | — | history pointer |
| `--contract` | history pointer | — | history pointer |
| `--report` | history pointer | — | history pointer |
| `--tests` | history pointer | — | history pointer |
| `--trigger` | — | — | required trigger type |
| `--no-persist` | — | print without writing | — |
| `--reason` / `--note` | — | — | text for `movement_trigger.reason` (`--note` is a flag alias) |

`jes state new` and `jes state move` append one line to `.jes/state/<branch>.history.jsonl` (same branch key as the state file). The line is a pointer: time, from mode, to mode, Work Order id, reason, git commit, and paths of a contract, report, or tests when those paths are known. It does not store the text of those files. The file is committed with the project. It is an index so an engineer or an agent can find a refactor, a review, or a document again. It is not the source of truth. If it disagrees with the code, a contract, a Work Order, or git, those win. `jes state show --history` lists the lines. `--wo <id>` keeps one Work Order.

A keyword heuristic remains only in [`integrations/cursor/runtime/state_tool.py`](integrations/cursor/runtime/state_tool.py), and only so this repository's own scenarios can run. That script is not installed into other projects. It treats `plan` as a substring, so `explanation` is classified as Plan. Do not use it as the way to adopt JES. The limit is recorded in [`integrations/cursor/RUNTIME.md`](integrations/cursor/RUNTIME.md) and in [`validation/FIELD_NOTES.md`](validation/FIELD_NOTES.md) (2026-11-14).

---

## Version

Current release: **v1.6.1** — optional evidence check on `jes check`  
Status: Core in **maintenance mode**; first Cursor end-to-end validation complete without Core changes

Lineage: `v1.0` Foundation → `v1.1` Architecture → `v1.2` Execution model → `v1.3` Implementation validation → `v1.4.0` Optional state commands → `v1.5.0` Per-branch state → `v1.6.0` Lifecycle operations → **`v1.6.1` Evidence check**  
(`v2.0` reserved for multi-integration portability.)

Constitutional Core rule: `validation/CORE_MAINTENANCE.md`  
Release evidence: `validation/MILESTONE_v13_first_implementation_validation.md`  
Matrix: `validation/MATRIX.md`

Next phase (in practice): `validation/PHASE_3_ENGINEERING_WORKFLOW.md`  
— Discover real Engineer workflow by building Jarvis with JES; log friction in `validation/FIELD_NOTES.md`.

See `CHANGELOG.md` for release notes.

---

*JARVIS Engineering System — November 2026*
