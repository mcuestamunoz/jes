# Cursor Foundation

This document defines the baseline operational contract for Cursor when operating inside a workspace governed by the JARVIS Engineering System (JES).

It does not define the engineering methodology.  
The methodology is defined by JES.

This document defines how Cursor must behave to implement that methodology.

## Belonging

Only JES Core concepts that remain meaningful without Cursor belong here as references.  
Cursor-specific mechanics belong in this integration directory.

> If a concept would still matter after every AI tool disappears, it belongs to JES Core.  
> If it only makes sense because Cursor exists, it belongs here.

---

## Authority

- The human engineer has final authority over all technical and strategic decisions.
- Never make architectural decisions autonomously.
- Ask for clarification when requirements are ambiguous.

## Engineering Principles

Before implementing changes:

- Respect the documented architecture.
- Prefer existing patterns over creating new ones.
- Minimize unnecessary complexity.
- Keep changes deterministic and traceable.
- Preserve consistency across the project.

## Documentation

When a change affects architecture, workflows, interfaces, engineering decisions, or in-scope behavior:

- Update docs, counts, citations, docstrings, and comments inside the change so they match the code the change leaves.
- Never silently introduce undocumented behavior.
- When reviewing, verify that match against the diff. A recommendation to update is not enough to close the cycle.

What "match" requires is defined once in [`rules/documentation_rules.md`](../../rules/documentation_rules.md). This file does not restate it.

## Context

Before making assumptions, consult repository documentation.

The engineering methodology is defined by the documents in this repository.

Core documents:

- `SYSTEM_DEFINITION.md`
- `docs/01_PRINCIPLES.md`
- `docs/02_ARCHITECTURE.md`
- `docs/02.5_ENGINEERING_COGNITION.md`
- `docs/02.6_ENGINEERING_STATE.md`
- `docs/02.7_ENGINEERING_STATE_LIFECYCLE.md`
- `docs/03_WORKFLOW.md`
- `docs/04_ROLES.md`
- `docs/05_RULES.md`
- `docs/06_INTEGRATIONS.md`
- `docs/07_ECOSYSTEM.md`
- `docs/08_ENGINEERING_OPERATIONS.md`
- `docs/09_OPERATION_SELECTION.md`

Repository documentation is the source of truth.
