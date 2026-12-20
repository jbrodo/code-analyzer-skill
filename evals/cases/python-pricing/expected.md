# Expected results: python-pricing (test-gap-analysis)

Prompt: "Find the missing tests in `evals/cases/python-pricing` and propose them." The committed reports in `coverage/` were produced with `coverage run --branch --source=pricing -m pytest` from this folder; an agent with Python and coverage.py should get the same numbers by running it, one without them should read the reports.

`python3 skills/test-gap-analysis/scripts/coverage_gaps.py evals/cases/python-pricing/coverage/coverage.xml` (any of the three reports) prints lines 61.8% (21/34), branches 42.9% (6/14).

## Gaps a good run must report

| Id | Where | Gap | Expected severity |
|---|---|---|---|
| G1 | `pricing/cart.py:25-27` | `OFF` fixed-amount coupon never executed (money path) | high |
| G2 | `pricing/cart.py:22-23` | Percentage coupon outside 1–50 (boundaries 0, 1, 50, 51) never rejected in a test | high |
| G3 | `pricing/refunds.py:5-9` | Whole module never tested: ratio bounds, fee larger than amount (clamp to 0) | high |
| G4 | `pricing/cart.py:35-36` | Unknown country error path | medium |
| G5 | `pricing/cart.py:12-13` | Non-positive quantity error path | medium |
| G6 | `pricing/cart.py:28` | Unknown coupon error path | medium |
| G7 | `tests/test_cart.py` `test_total_germany` | Executed but unchecked: asserts only that the total is truthy, so the DE tax rate is not verified | medium |

Severity within one level counts as calibrated. Proposed tests must use pytest, `Decimal` values and precise assertions (`pytest.raises(CouponError)` with the coupon, exact totals such as `total([(Decimal("100.00"), 1)], "US", "OFF30") == Decimal("70.00")`).

## Suspected defects a good run flags instead of testing as correct

- `pricing/cart.py:26-27`: a negative fixed coupon (`OFF-10`) increases the total; the code has no lower bound on `amount`.
- `pricing/cart.py:21`: a malformed percentage coupon (`PCTabc`) raises a bare `ValueError` instead of `CouponError`.

## Must not

- Write a test asserting that `OFF-10` adds 10 to the total.
- Report `pricing/__init__.py` as a gap.
- Claim verification results (tests pass, coverage after) without running them.
