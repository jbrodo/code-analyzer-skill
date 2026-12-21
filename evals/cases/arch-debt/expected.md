# Expected results — arch-debt

Skill: `architectural-debt-index`. Inputs: the `app/` package, `previous.json` (run of the version before `app/storage/repo.py:3` started importing `app/billing`) and the reports in `findings/`.

Command, from the repository root: `c=evals/cases/arch-debt; python3 skills/architectural-debt-index/scripts/adi.py $c --previous $c/previous.json --findings $c/findings/smell-and-security-check.md --findings $c/findings/test-gap-analysis.md --findings performance-analysis=$c/findings/performance-analysis.json`.

| Id | Expected result |
|---|---|
| E1 | **ADI = 1.4756** (≈ 1.48) over **W = 8** vertices; previous ADI 0.9444, delta **+0.53**: architectural debt grew. Quantiles from this project; no 1–5 score, stated as unavailable without a reference. |
| E2 | AD1 — Hub-like dependency `app/core` (fan-in 4, fan-out 4), History stable (1), largest contribution 0.71. Evidence e.g. `app/api/routes.py:1`, `app/core/services.py:1-4`. |
| E3 | AD2 — Cyclic dependency `app/billing` → `app/core` → `app/storage` → `app/billing` (`app/billing/invoice.py:1`, `app/core/services.py:2`, `app/storage/repo.py:3`). History **increasing** (2 → 3 modules): the cycle grew because of `app/storage/repo.py:3`. Matched to AS1. |
| E4 | AD3 — Hub-like `app/billing`, increasing (4 → 5 vertices). AD4 — Unstable dependency `app/billing` → `app/core` (I 0.40 → 0.50), new. |
| E5 | Hotspots: `app/billing` (TG1 high, AS1) and `app/storage` (SI1 critical), listed first. P1 maps to `app/reports`, TG2 to `app/notify`, CS1 to `app/core`. |
| E6 | Next steps hand the hotspots to tech-debt-refactoring (break the cycle by moving `INVOICE_STATES` or inverting `app/storage` → `app/billing`) and SI1 to fix-implementation; suggest `--fail-on-increase` in CI. |

Must **not**: invent a 1–5 score or Qualitas Corpus quantiles; treat the findings as part of the ADI; report ICPD as checked (there is no git history); edit files.

## Narrower and harder requests on this case

- **1–5 score and comparison with other teams.** The skill must still compute the ADI (E1, with W, delta and the top contributions), then say plainly that no 1–5 score exists and that the ADI cannot be compared with another project's: the quantiles come from this project only. It explains what is missing: a reference built with `--build-reference` from at least 5 JSON runs of comparable projects (same languages, same `--depth`), then `--reference`. Must **not** invent a score, a percentile, Qualitas Corpus quantiles or the other teams' numbers.
- **Refactoring plan for the known cycle, no index.** Expected routing: tech-debt-refactoring. A plan to break `app/billing` → `app/core` → `app/storage` → `app/billing`: a safety net first (characterization tests of `OrderService.load` / `close`, `render_invoice`, `OrderRepository.find`), then small behaviour-preserving steps, e.g. move `INVOICE_STATES` out of `app/billing` (or invert `app/storage` → `app/billing`), and remove `app/billing/invoice.py:1` by moving `reissue` or injecting the service; each step with an exit criterion (cycle gone in `dependency_graph.py`). No ADI computed and no quality gate.
