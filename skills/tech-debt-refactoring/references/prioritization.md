# Prioritizing technical debt

The goal is the best return on the effort the team can spend, in the direction of the stated goal. Scores order the list; the one-sentence reason for each top item matters more than the number.

## Scoring model

Score each factor 1–5 from evidence; write the evidence next to the score.

| Factor | 1 | 3 | 5 |
|---|---|---|---|
| **Interest (I)**: recurring cost now | rarely touched, no defects | changed monthly, occasional bug or slowdown | in the top hotspots, repeated defects or incidents, slows most changes in the area |
| **Goal alignment (G)** | unrelated to the goal | indirectly helps | blocks or directly speeds up the goal |
| **Risk reduction (R)** | cosmetic | removes a likely source of bugs | removes a security, data-loss or outage risk, or an end-of-life dependency |
| **Effort (E)**: principal | S: ≤ 1 day | M: ≤ 1 week / L: ≤ 1 sprint | XL: multi-sprint |
| **Change risk (C)** | well tested, small blast radius | partial tests | no tests, wide blast radius, shared contract |

Effort maps S = 1, M = 2, L = 3, XL = 5.

**Priority = (2·I + G + R) / (E + C − 1)**

Interest weighs double because it is what the team pays every week. Change risk is reduced by adding a safety net: re-score an item after its tests exist, and the score usually rises. Items with C = 5 get a prerequisite item "add characterization tests" placed before them.

## Quadrants

| | Low effort (E ≤ 2) | High effort (E ≥ 3) |
|---|---|---|
| **High value** (2·I + G + R ≥ 12) | **Do now**: quick wins, next sprint | **Plan**: phased, with milestones and a metric |
| **Low value** | **Opportunistic**: fix when touching the code (boy-scout rule) | **Accept / monitor**: record the decision and a trigger to revisit |

A trigger to revisit is concrete: "when we change pricing rules", "before upgrading to framework vN", "if this file gets more than 10 commits a quarter".

## Ordering rules
1. Prerequisites first: safety nets (tests), seams (interfaces to inject), and build fixes that unblock the rest.
2. Then items in the goal's path, by priority.
3. Security and end-of-life items with real exposure go first regardless of score; hand vulnerabilities to **smell-and-security-check** / **fix-implementation**.
4. Group items in the same area into one change only when they share the safety net; otherwise keep them separate to keep reviews small.
5. Fit the plan to the stated capacity. If the capacity is unknown, assume ~20% of team time and say so.

## Making the case
For each item in **Do now** and **Plan**, state the payoff in the terms of the goal: hours saved per change (estimate × changes per quarter), incidents avoided, upgrade unblocked, onboarding time. Mark every number as measured or estimated.
