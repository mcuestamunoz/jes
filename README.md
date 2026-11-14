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
    version: "1.3"
```

`"1.3"` is the latest git tag of this methodology (`v1.3`). The number `1.4.0` in [`pyproject.toml`](pyproject.toml) is the unreleased package that adds `jes check`. That tag does not exist yet. Do not pin `1.4.0` until `v1.4.0` is on the remote. `v2.0` stays reserved for a second integration.

**Keep cycle state in the project.** [`.jes/README.md`](.jes/README.md) is the owner of that folder. When a cycle must outlive the session ([`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`](docs/02.7_ENGINEERING_STATE_LIFECYCLE.md)), the state file is `.jes/state/engineering_state.json` in that project. The fields are [`docs/02.6_ENGINEERING_STATE.md`](docs/02.6_ENGINEERING_STATE.md). `docs/02.6` does not require a file; `jes state` and `jes check` read that JSON path from the current directory. Create the file with an explicit mode (no keyword guess):

```bash
jes state new --mode Explore
```

**Give agents one entry point.** JES does not ship an `AGENTS.md` or a Cursor rule for other repositories. [`integrations/cursor/rules/`](integrations/cursor/rules/) is reserved and empty. In the project, add a short file (for example `AGENTS.md`, or a Cursor rule if you use Cursor) that links this reading list, `.jes/state/engineering_state.json`, and the Work Order template if you use one. Do not paste Core text into that file.

**Work Orders, when you dispatch work.** Copy [`integrations/agent_sdk/templates/work_order.md`](integrations/agent_sdk/templates/work_order.md) into `<project>/.jes/bot/orders/<id>.md`. The template says how it maps to Engineering State. The Agent SDK runtime is not in this repository: [`integrations/agent_sdk/README.md`](integrations/agent_sdk/README.md) points at a separate project and says it is not deployed. The template is usable without that runtime.

**Optional check in CI.** No rule requires `jes check` ([`docs/05_RULES.md`](docs/05_RULES.md) `R-INT-1`; [`rules/documentation_rules.md`](rules/documentation_rules.md) says the project may write its own script). JES does not ship a workflow file. After the `v1.4.0` tag exists:

```bash
pip install "git+https://github.com/mcuestamunoz/jes@v1.4.0"
jes check
```

Until that tag exists, install a checkout that contains the package (`pip install -e .` from this repository, or `pip install "git+https://github.com/mcuestamunoz/jes@<commit>"`). The `v1.3` tag does not include the command. Default path: `.jes/state/engineering_state.json` in the current directory. `--state` selects another file. Exit 0 is valid, 1 is an invalid state, and 2 is a refused move, a missing or unreadable file, or a bad invocation. One function does the check: `jes.check.validate_state`. One schema: [`src/jes/engineering_state.schema.json`](src/jes/engineering_state.schema.json).

### Start a cycle, and close it

The Engineer states a Cycle Intent. What counts as one, and when state is created or restored, is [`docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`](docs/02.7_ENGINEERING_STATE_LIFECYCLE.md). The Engineer does not have to name an operation.

The phases, including Documentation and Completion, and the shorter minimum cycle, are [`docs/03_WORKFLOW.md`](docs/03_WORKFLOW.md):

```text
Intent -> Analysis -> Design -> Plan -> Implementation -> Validation -> Documentation -> Completion
```

Completion is the Engineer's ([`docs/04_ROLES.md`](docs/04_ROLES.md)). Do not mark a Work Order done until its Closure checklist holds. The checklist is in the Work Order template. The rule it applies is [`rules/documentation_rules.md`](rules/documentation_rules.md) (`R-ENG-1` in [`docs/05_RULES.md`](docs/05_RULES.md)).

### Language of intents

`jes state` works in any repository after the package is installed. It does not guess the mode from English words. `--mode` is required:

```bash
jes state interpret --message "Explain how the planner works." --mode Explore
jes state move --mode Plan --trigger objective --reason "Scope is bounded"
jes state show
jes state validate
```

`jes state validate` is the same check as `jes check`.

`jes state new` and `jes state move` append one line to `.jes/state/history.jsonl`. The line is a pointer: time, from mode, to mode, Work Order id, reason, git commit, and paths of a contract, report, or tests when those paths are known. It does not store the text of those files. The file is committed with the project. It is an index so an engineer or an agent can find a refactor, a review, or a document again. It is not the source of truth. If it disagrees with the code, a contract, a Work Order, or git, those win. `jes state show --history` lists the lines. `--wo <id>` keeps one Work Order.

A keyword heuristic remains only in [`integrations/cursor/runtime/state_tool.py`](integrations/cursor/runtime/state_tool.py), and only so this repository's own scenarios can run. That script is not installed into other projects. It treats `plan` as a substring, so `explanation` is classified as Plan. Do not use it as the way to adopt JES. The limit is recorded in [`integrations/cursor/RUNTIME.md`](integrations/cursor/RUNTIME.md) and in [`validation/FIELD_NOTES.md`](validation/FIELD_NOTES.md) (2026-11-14).

---

## Version

Current tagged release: **v1.3** — First Incremental Implementation Validation  
Status: Core in **maintenance mode**; first Cursor end-to-end validation complete without Core changes

Unreleased package version in `pyproject.toml`: **1.4.0** for the optional `jes check` command. The `v1.4.0` tag is not created yet.

Lineage: `v1.0` Foundation → `v1.1` Architecture → `v1.2` Execution model → **`v1.3` Implementation validation**  
(`v2.0` reserved for multi-integration portability.)

Constitutional Core rule: `validation/CORE_MAINTENANCE.md`  
Release evidence: `validation/MILESTONE_v13_first_implementation_validation.md`  
Matrix: `validation/MATRIX.md`

Next phase (in practice): `validation/PHASE_3_ENGINEERING_WORKFLOW.md`  
— Discover real Engineer workflow by building Jarvis with JES; log friction in `validation/FIELD_NOTES.md`.

See `CHANGELOG.md` for release notes.

---

*JARVIS Engineering System — November 2026*
