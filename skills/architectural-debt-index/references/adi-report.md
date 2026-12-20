# ADI report template

Extends `references/report-format.md`. Use the user's format when they ask for one.

```markdown
## Summary
<2–4 sentences: ADI and what drives it, the trend, the modules where debt meets high-severity findings, the single most valuable action.>

**Scope:** <root, subtree>   **Module unit:** <package / namespace / directory, --depth N>   **Languages:** <…>
**Comparison:** <single version | previous run file | git revision>   **Quantile reference:** <this project | external, N projects, how chosen>
**Findings linked:** <skills and files passed with --findings, or "none">

## Index
| Metric | Value |
|---|---|
| ADI | 1.48 (previous 0.94, +0.53) |
| Score 1–5 | 4 (quantile 0.70 of 5 reference projects) · or "not available: no reference" |
| W (affected vertices) | 8 of 9 modules |
| Smells in the index | 4 (CD 1, HL 2, UD 1); ICPD 1 listed, not in the index |
| Resolved since previous | 0 |

## Smells by contribution
| Id | Type | Modules | Severity raw → q | PageRank → q | ASIS | w | History | Contribution | Linked findings |
|---|---|---|---|---|---|---|---|---|---|
| AD1 | HL | `app/core` + 7 neighbours | 8 → 0.75 | 2.04 → 0.94 | 0.71 | 8 | stable (1) | 0.71 | CS1 |

### AD1 — Hub-like dependency: `app/core` · contribution 0.71
- **Evidence:** one `file:line` per edge you confirmed (e.g. `app/api/routes.py:1` → `app/core`).
- **Why it costs:** what cannot change, build, test or deploy independently; past co-changes.
- **Linked findings:** ids with skill and severity.
- **Restructuring:** smallest blast radius (port/interface, split, move type, event, merge).
- **Guard:** rule that prevents regression (ArchUnit, import-linter, dependency-cruiser, `adi.py --fail-on-increase`).

## Modules: debt and findings
| Module | ADI share | Findings by severity | Skills | Ids | Hotspot |
|---|---|---|---|---|---|

## Not checked / limits
<module-level only, pattern-matched edges, quantile reference, shallow history, ICPD not run, smell types outside the index (layer violations, god components).>

## Next steps
<At most 5, highest value first.>
```

Conventions:
- Ids `AD1…` follow the script's order (contribution, descending), so they can be referenced in follow-ups ("plan AD2").
- Round to 2 decimals in prose; keep the script's 4 decimals in tables when the user compares runs.
- When the user asks only for the number, give ADI, comparison, reference and the top 3 smells.
