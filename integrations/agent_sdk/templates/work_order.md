# Work Order template

> Project-owned. Copy into `<project>/.jes/bot/orders/<id>.md`.  
> This file is a **projection** of Engineering State (`docs/02.6`) for dispatch.  
> It is not a second board and not a place for product-specific status enums.

```yaml
id: WO-001
status: queued          # queued | accepted | done | cancelled  (queue only — NOT Core execution_status)
created: YYYY-MM-DD
engineer:               # who holds ★

# --- maps to Engineering State (Core) ---
cycle_intent: ""
scope: ""
current_mode: Explore   # Core mode enum only
active_operation: null  # Core operation enum or null
authority_gates:
  - Engineer ★ review and merge of PR to main
  - No bot merge / tag / deploy
open_questions: []
required_artifacts: []

# --- dispatch / closure hints (not Core fields) ---
suggested_operation: Plan   # hint for Selection; Selection may override
git_branch: jes-bot/WO-001-<slug>   # HARD RULE: one branch per WO; see rules/git_promotion_v0.md
done_when: ""
out_of_scope: []
allowed:
  - Commits only on jes-bot/WO-001-<slug>
  - Open / update PR targeting main
forbidden:
  - Push or merge to main
  - Shared long-lived jes_bot branch
  - Create tags v0.x.y
  - Deploy / restart production
notes: ""
```

## Mapping rules

| WO field | Engineering State |
|---|---|
| `cycle_intent` | `cycle_intent` |
| `scope` | `scope` |
| `current_mode` | `current_mode` (Core enum) |
| `active_operation` | `active_operation` |
| `authority_gates` | `authority_gates` |
| `open_questions` | `open_questions` |
| `required_artifacts` | `required_artifacts` |
| `status` (queued/…) | **not mapped** — queue hygiene only |
| `done_when` | guides closure checks; may inform artifacts / validation text |
| product Buy / ticket id | put in `cycle_intent` or `movement_trigger.reason` when accepting |

## Accept checklist

1. Read this WO + current `.jes/state/engineering_state.json`.
2. If conflict → `execution_status = blocked`; ask Engineer.
3. Else rewrite live Core fields from this WO and proceed via Operation Selection.
4. If the WO mutates git: confirm `git_branch` matches `jes-bot/<id>-<slug>` and `allowed` / `forbidden` include the HARD RULE (`../rules/git_promotion_v0.md`).
5. On done (bot side): artifacts + PR URL; Core state awaiting Engineer ★ merge — **do not merge**.
6. After Engineer merge, and only if the closure checklist below holds: runtime host may `git pull origin main`; then mark WO `done` / cycle `closed` per Lifecycle.

## Closure checklist

Do not mark this WO `done` until all of the following hold. The rule text lives once in [`rules/documentation_rules.md`](../../../rules/documentation_rules.md).

1. The project file that owns this WO's progress matches `done` or still open. Other files link to it.
2. Every path and symbol this WO cites still exists. Citations use a symbol, not a line number.
3. Any count this change invalidated is updated, or points at the file that computes it.
4. Docstrings and comments in the touched code match the behavior the change left.
