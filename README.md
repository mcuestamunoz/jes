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

Projects that adopt JES declare the version they use:

```yaml
engineering:
  methodology:
    name: JES
    version: "1.3"
```

The methodology remains independent of any specific project.  
Projects consume JES. They do not contain it.

### Optional state check

`jes check` is an optional command. No rule in `docs/05_RULES.md` requires it (`R-INT-1`, principle P6: the methodology is not owned by this tool). It exists because a real session wrote an Engineering State file the contract does not allow (`validation/FIELD_NOTES.md`, 2026-10-28). It is not itself a rule: `R-GRW-2` says a pattern becomes a rule only after it proves value in more than one context. A project may run it in CI, or write its own script, as `rules/documentation_rules.md` already says.

From a checkout of this repository:

```bash
pip install -e .
jes check
```

A consumer pins a tag. The tag proposed for this checker is `v1.4.0` (not created yet; `v2.0` stays reserved for a second integration):

```bash
pip install "git+https://github.com/mcuestamunoz/jes@v1.4.0"
```

The default file is `.jes/state/engineering_state.json` in the current directory. `--state` selects another file. Exit 0 means valid, 1 means invalid and lists the errors, 2 means the file is missing or the command was misused. The same function is `jes.check.validate_state`, which the Cursor state tool calls. There is one schema: `src/jes/engineering_state.schema.json`.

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

*JARVIS Engineering System — August 2026*
