# Cursor Policy — Explain v0

Non-destructive Operation validating Communication.

## Objective

> Communicate an Explanation artifact from Engineering State (+ optional Understanding).

## Difference from Research

- Research gathers/structures context → Understanding
- Explain communicates existing understanding → Explanation

When Explain is in Available Operations, `advances_cycle_intent` selects Explain instead of Research if the Cycle Intent contains `explain`, `summarize`, or `describe`. When Explain is not in the catalog, that same intent selects Research.

## Non-goals

- No deep research pass
- No mode change
- No implementation proposals
- No Cognition doc coupling

## Command

```bash
python3 integrations/cursor/runtime/explain.py run
```
