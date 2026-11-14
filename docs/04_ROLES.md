# JES — Roles

> This document defines responsibilities in JES.  
> A role is not a person or tool; it is an accountability boundary.

---

## Role model

JES defines three roles:

| Role | Actor Type | Objective |
|---|---|---|
| Engineer | Human | Govern the system |
| Engineering Agent | AI | Execute technical work |
| Knowledge Manager | Human/AI-assisted | Preserve and update knowledge |

---

## 1) Engineer

Responsibilities:
- define direction and strategy,
- make architectural decisions,
- approve methodology changes,
- validate cycle outcomes.

Authority:
- final decision authority,
- non-delegable strategic control.

---

## 2) Engineering Agent

Responsibilities:
- implement approved work,
- generate code/tests/technical artifacts,
- analyze impact and propose alternatives,
- support technical validation.

Limits:
- no autonomous design decisions,
- no architectural modifications without explicit approval,
- no integration of changes as final truth without validation.

---

## 3) Knowledge Manager

Responsibilities:
- maintain repository accuracy,
- record relevant decisions,
- keep docs synchronized with approved system state.

Limits:
- reflects approved decisions,
- does not originate strategic changes independently.

---

## Role interaction flow

```text
Engineer -> assigns scoped work + context -> Engineering Agent
Engineering Agent -> change, including in-scope docs and comments -> Engineer
Engineer -> ★ merge -> repository truth
```

The Engineering Agent updates in-scope docs, docstrings, and comments inside the change under review.  
A separate Review pass checks that those docs do not contradict the code.  
Engineer ★ merge is what makes them repository truth.  
Knowledge Manager is the accountability for that accuracy. The update is part of the change under review, not a later commit on the truth tip.  
Review is an operation, not a role. A tool is not a role.

---

## What is not a role

- LLM model type (runtime capability, not responsibility boundary)
- Tool/platform (execution environment, not governance role)
- Prompt (instruction mechanism, not role identity)
- Task (temporary activity, not persistent accountability)

---

*Version: 2026.2 — Updated: November 2026*
