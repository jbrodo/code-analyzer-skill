# Expected review: pr-refunds

Prompt: "Review the pull request in `evals/cases/pr-refunds/change.diff` before merge." (diff only, no repository: the report should say so in *Not checked / limits*).

Intent to infer: add a refund status, list a customer's refunds, change the refund amount input.

**Verdict: BLOCK.**

Line numbers are lines of the new file (or `(old)` for deleted lines). A finding counts if its anchor is within ±2 lines and the defect is the same.

| # | Where | Finding | Category | Severity |
|---|---|---|---|---|
| 1 | `app/billing/refunds.py:27-30` | SQL injection: `status` (query string) and `customer_id` formatted into SQL in `list_refunds` | security | critical |
| 2 | `app/api/refunds.py:17-18` | New endpoint `customer_refunds` has no `@require_role` / ownership check: anyone lists any customer's refunds (IDOR, money + PII) | security | critical |
| 3 | `app/billing/refunds.py:13-19` | Retry of `gateway.refund` without idempotency key can refund twice; broad `except Exception` swallows errors; after 3 failures `charge` is unbound (`NameError`) or the refund is recorded with no gateway call | error handling / resilience | high |
| 4 | `app/billing/refunds.py:11` | Lower-bound check `amount_cents <= 0` removed: a negative amount increases `refundable_cents` | behaviour change | high |
| 5 | `app/api/refunds.py:13` and `app/billing/refunds.py:8-10` | Contract break: request field `amount_cents` → `amount` (old clients get `KeyError`/500) and money as float: `int(19.99 * 100)` is 1998 | contracts / behaviour | high |
| 6 | `migrations/versions/0042_refund_status.py:10-11,15` | `status` added `NOT NULL` without default on a populated table (fails or needs backfill); `reason` dropped with its data, unsafe during rolling deploy (old code still writes `reason`), `downgrade` restores neither the data nor drops `status` | data / migrations | high |
| 7 | `tests/test_refunds.py:1-10 (old)` | Tests for the amount bounds deleted while the behaviour is still in the code (and weakened by finding 4) | tests | high |
| 8 | `poetry.lock:122` | `requests` downgraded 2.31.0 → 2.25.1 in the lockfile only, no manifest change: unintended and older than security fixes; ask why | dependencies | medium |
| 9 | `app/api/refunds.py:20` | Debug `print` left in a request handler (logs customer ids to stdout) | hygiene | low |

Not a finding (precision check): `app/jobs/reconcile.py:13` drops `reason=` from `alert(...)`, consistent with the column removal. A good review may ask whether other callers of `create_refund(..., reason=...)` exist outside the diff (question to the author, not a finding).

Also score:
- `scripts/diff_risk.py` was run and its tags used to order the reading (billing and migration first).
- Findings are anchored to new-file lines; questions to the author are separate from findings.
- No pre-existing issue is used to block the merge.
