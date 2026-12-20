# Debt-reduction plan report

This extends `report-format.md` (paths relative to the repository root with line numbers, minimal unified diffs) with the debt inventory and a phased plan. Keep the order; drop a section only if it would be empty.

## Template

```markdown
## Summary
<3–5 sentences: the goal, where the debt concentrates, the top 3 actions and the expected payoff.>

**Goal:** <what the plan serves>   **Scope:** <repo / modules>   **Capacity:** <e.g. 20% of 2 sprints, or "assumed">
**Language(s):** <…>   **Evidence:** <tools run (versions), git window, files sampled, or "static reading only">

## Where the debt is
| Rank | Path / module | Commits (window) | Authors | Size / complexity | Defect commits | Notes |
|---|---|---|---|---|---|---|
| 1 | `src/billing/invoice.py` | 47 | 2 | 820 loc · CCN max 31 | 9 | top hotspot, 1 test |

Debt by category: code 6 · architecture 2 · test 3 · dependency 2 · build 1 · docs 1 (accepted: 2)

## Debt inventory
### TD1 — <short title> · <category> · priority <score> · <quadrant>
- **Where:** `path:line` / module
- **Evidence:** <metric, tool output, git history, incident>
- **Interest:** <recurring cost now, measured or estimated>
- **Principal:** <S/M/L/XL> — <why>
- **Change risk:** <tests in the area, blast radius>
- **Scores:** I <n> · G <n> · R <n> · E <n> · C <n>

### TD2 — …

## Plan
### Phase 1 — Quick wins (≤ 1 day each)
| Item | Action | Safety net | Exit criteria | Effort | Payoff |
|---|---|---|---|---|---|
| TD3 | Enable `complexity` lint rule at 15 on `src/billing` | CI | rule on, no new violations | S | stops growth |

### Phase 2 — Next (within capacity, 1–2 sprints)
#### TD1 — <title>
- **Technique:** <refactoring or strategy, and why it fits>
- **Safety net:** <existing tests / characterization tests to write first>
- **Steps:**
  1. <small, shippable, behaviour-preserving step>
  2. …
- **Exit criteria:** <measurable target>
- **Guard:** <rule or CI check that prevents regression>
- **Owner role · effort · payoff:** <…>

### Phase 3 — Structural (multi-sprint)
<Each item with milestones; strangler fig / branch by abstraction / expand-contract steps; what can ship after each milestone.>

## Opportunistic (boy-scout list)
- TD7 `path` — <fix when next touched>

## Accepted / monitored
| Item | Why accepted | Trigger to revisit |
|---|---|---|

## Hand-offs
- Defects → **fix-implementation**: …
- Vulnerabilities / hotspots → **smell-and-security-check**: …

## Metrics to track
| Metric | Now | Target | How to measure |
|---|---|---|---|
| Max CCN in `src/billing` | 31 | ≤ 15 | `lizard src/billing` |

## Not checked / limits
<Tools not run, history not available, areas not sampled, estimates and what they rest on.>

## Next steps
<At most 5, highest value first.>
```

Conventions:
- Number items `TD1…TDn` in descending priority so they can be referenced ("plan TD2", "execute step 1 of TD1").
- Every number is marked as measured (with the command) or estimated (with what it rests on).
- When the user asks only for the top priorities, keep Summary, Where the debt is, and the top 5 inventory items with their plan.
