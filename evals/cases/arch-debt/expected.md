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
