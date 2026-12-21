---
name: architectural-debt-index
description: Compute the Architectural Debt Index (ADI) from architectural smells, their severity, PageRank centrality and history, and link it to findings of the other analysis skills. Use to measure, track or compare architectural debt.
---

# Architectural debt index

Measure architectural debt as one number that can be tracked over time and explained smell by smell, then show where it meets the defects, vulnerabilities, test gaps and hotspots found by the other skills. The method is the **Architectural Debt Index** of Roveda, Arcelli Fontana, Pigazzini and Zanoni, *Towards an Architectural Debt Index*, SEAA 2018 ([doi:10.1109/SEAA.2018.00073](https://doi.org/10.1109/SEAA.2018.00073), [open access](https://boa.unimib.it/handle/10281/215588)).

```
ASIS(AS) = quantile(Severity(AS)) × quantile(PageRank(AS))
ADI      = Σ ASIS(AS) × w(AS) × History(AS) / W
```

Every term, its source in the paper and every place this implementation had to choose are in `references/adi-method.md`. Read it before you explain a number.

Related skills: **smell-and-security-check** validates individual architectural smells and gives the quality gate; **tech-debt-refactoring** turns the debt into a prioritized plan; the other skills supply the findings this one links to modules. This skill measures; it does not decide a gate, and it does not change code.

## Workflow

### 1. Fix the scope and the comparison
- Scope: repository, subtree or service. Write it in the report together with the module unit (`--depth N` groups modules; keep the same depth for every run you compare).
- Comparison: one version only (History = 1 for every smell), an earlier run (`--previous run.json`), or a git revision (`--previous-rev v1.4`). Prefer a revision or a saved run when the user asks about a trend, a release or a PR.
- Cross-project comparison and the 1–5 score need a reference distribution (step 5). Without one, say the ADI ranks smells *inside* this project and is not comparable to another project's ADI.

### 2. Detect the stack
Run `python3 scripts/detect_stack.py <repo-root>`. Read only the language guides in `references/languages/` that apply, to know the module unit and how imports can hide (dynamic imports, DI by name, generated code).

### 3. Run the index
```bash
python3 scripts/adi.py <repo-root> [--depth N] [--previous-rev REV | --previous run.json] [--icpd] --json > adi.json
python3 scripts/adi.py <repo-root> [same options]          # Markdown report
```
- The script builds the internal dependency graph with `scripts/dependency_graph.py` (the same one used by smell-and-security-check), detects **Cyclic Dependency (CD)**, **Hub-Like Dependency (HL)** and **Unstable Dependency (UD)**, computes PageRank, quantiles, History, `w`, `W` and the ADI, and numbers smells `AD1…` by contribution.
- `--icpd` adds **Implicit Cross-Package Dependency** (files in different modules that change together with no import between the modules) from `git log`. As in the paper it is listed but kept out of the index; `--icpd-in-index` adds it. Say when the clone is shallow.
- Read-only: it reads files and `git log` / `git archive` output and never writes inside the repository. Keep JSON outputs outside the checkout or in a path the user chose.

### 4. Link the findings of the other skills
Pass the reports or JSON of the other skills with `--findings` (repeatable, `[skill=]file`). Accepted inputs and how they are mapped are in `references/findings-integration.md`: Markdown reports in this repository's formats (`F`, `CS`, `AS`, `SI`, `SH`, `VD`, `SP`, `PI`, `DH`, `SC`, `IC`, `TD`, `TG`, `P`, `R` ids) and the JSON of `scan_secrets.py`, `supply_chain_scan.py`, `diff_risk.py`, `debt_hotspots.py` and `coverage_gaps.py`.
- Each finding is mapped to its module; each smell lists the findings in its core modules; each `AS` item of smell-and-security-check is matched to the detected smell it describes. An `AS` item marked `false positive` removes that smell from the index; `accepted` keeps it in the index and labels it.
- The module table ranks **hotspots** first: modules that carry architectural debt *and* at least one `critical` or `high` finding. These are where restructuring pays twice.
- If no reports exist and the user wants the combined view, run the other skills first or ask which ones; do not invent findings.

### 5. Reference distribution (optional)
The paper's quantiles come from 109 Qualitas Corpus projects; that dataset is not shipped. To compare projects or to get the 1–5 score, build a reference from JSON runs of comparable projects (same languages, same `--depth`):
```bash
python3 scripts/adi.py --build-reference ref.json runA.json runB.json runC.json runD.json runE.json
python3 scripts/adi.py <repo-root> --reference ref.json
```
At least 5 projects are needed for a score. Say how many projects the reference has and how they were chosen.

### 6. Validate before you report
For the top smells by contribution, confirm the edges in the source: open one `file:line` per edge from the evidence. Drop edges that are not real imports (comments, strings, test-only code if out of scope) and re-run. Check the declared architecture (ADRs, layer rules): an intended hub, such as a composition root, is still debt in the index but is reported as accepted with its reason.

### 7. Report
Use `references/adi-report.md`. Lead with the ADI, W, the comparison (delta and the smells that drove it) and whether a score is available. For each top smell give severity basis, PageRank, History, contribution and the linked findings. End with the module table, "Not checked / limits" and at most 5 next steps, including explicit handoffs of structural hotspots to **tech-debt-refactoring** and confirmed implementation defects to **fix-implementation**. For a comparable baseline, include a CI command using `--fail-on-increase` with that baseline. Exit 1 signals regression and exit 2 invalid input.

## Rules
- Never invent smells, edges, quantiles or findings. Every number comes from `scripts/adi.py` output or from a calculation you show.
- Always state the quantile reference (this project or external, with size) and the History source. An ADI without them cannot be interpreted.
- Compare only runs with the same scope, `--depth`, options and reference. Otherwise say the numbers are not comparable.
- Keep the families apart: the ADI measures architectural debt only. Findings from other skills explain and prioritize it; they never change the index, except an `AS` item marked false positive.
- Differences from the paper (module-level graph, many languages, mid-rank quantiles, PageRank scaling, per-component cycles, vertices for `w` and `W`) are documented in `references/adi-method.md`; mention them when a reader may compare with Arcan results.
- Do not edit files. Hand restructuring to **tech-debt-refactoring** and fixes to **fix-implementation**.
