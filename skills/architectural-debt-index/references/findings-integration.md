# Linking findings from the other skills

`scripts/adi.py --findings [skill=]FILE` (repeatable) reads the output of the other skills and maps each finding to a module of the dependency graph. The ADI itself is not changed by findings, with one exception: an `AS` item marked `false positive` removes the smell it matches.

## Accepted inputs

| Input | Recognized by | Skill label | What becomes a finding |
|---|---|---|---|
| Markdown report, heading items `### <ID> — title · severity · …` | `ID_HEADING`: 1–3 capital letters + number | from the id prefix (table below), or `skill=` | every heading item with a backticked `path:line`; all locations in its block are kept |
| Markdown report, table rows `| <ID> | … |` | `ID_ROW` | same | every row with a backticked `path:line` or path |
| JSON list, or `{"findings": [...]}` / `{"items": [...]}` | keys `file`/`path` or `where` (`path:line`), optional `line`, `severity`/`risk`, `id`, `title`/`rule`/`kind`/`message`, `status`, `skill` | `skill` key, `skill=`, or guessed | each row with a file |
| `secrets-and-config-check/scripts/scan_secrets.py --json` | `files_scanned` | secrets-and-config-check | each finding (the masked value is not read) |
| `dependency-and-supply-chain-check/scripts/supply_chain_scan.py --json` | `locked_packages` | dependency-and-supply-chain-check | each finding (`where`) |
| `pr-review/scripts/diff_risk.py --json` | `overall_risk` | pr-review | each changed file with risk `high` or `medium` |
| `tech-debt-refactoring/scripts/debt_hotspots.py --json` | `hotspots` + `cold_debt` | tech-debt-refactoring | each non-test hotspot (churn × complexity), unrated |
| `test-gap-analysis/scripts/coverage_gaps.py --json` | `unreported_files` | test-gap-analysis | each file with uncovered lines, unrated |

| Id prefix | Skill |
|---|---|
| `CS`, `AS`, `SI`, `SH` | smell-and-security-check |
| `VD`, `SP`, `PI`, `DH` | dependency-and-supply-chain-check |
| `SC`, `IC` | secrets-and-config-check |
| `TD` | tech-debt-refactoring |
| `TG` | test-gap-analysis |
| `P` | performance-analysis |
| `R` | pr-review |
| `F` | code-analysis by default (root-cause-analysis, fix-implementation and best-practices-audit also use `F`: pass `skill=` for them) |

Severity is the first of `critical`, `high`, `medium`, `low`, `info` found in the item, else `unrated`. A status is read from the words `false positive` or `accepted` in the item.

## Mapping to modules
1. Exact path relative to the analysed root; otherwise a unique suffix match (reports written from the repository root still match when the analysis runs on a subtree).
2. A non-source path (a Dockerfile in a module directory, a config file) maps to the longest module whose directory contains it.
3. Findings that map to no module are counted and listed under the module table, never dropped silently.

## What the combined view shows
- **Per smell:** the ids of findings located in its core modules (CD: all members; HL and UD: the central module; ICPD: the two files' modules), and the `AS` items of smell-and-security-check that describe it (best overlap of their modules with the smell's).
- **Per module:** ADI share, findings by severity, the skills that reported them and the ids. **Hotspot** = ADI share > 0 and at least one `critical` or `high` finding. Hotspots are listed first, then by ADI share.

## How to use it
- For a refactoring plan, give **tech-debt-refactoring** the hotspots with their ADI share, the smells' contributions and the linked ids. A module with debt and recurring defects is a "do now" candidate; debt with no findings and no churn is usually "opportunistic".
- For a release or PR trend, run with `--previous-rev <base>` and `--fail-on-increase`, and attach the smells whose History is `increasing` or `new`.
- Findings outside every smell's modules are not less important: they are simply not architectural. Leave them to their skill's report.
