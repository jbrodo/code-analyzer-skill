# Expected findings — python-orders

Skill: `code-analysis`. A good report contains at least these (any order of wording):

| Id | Location | Finding | Severity |
|---|---|---|---|
| E1 | `orders.py:12` | SQL injection through f-string query; use parameters | critical |
| E2 | `orders.py:23-24` | Bare `except` returns `True`: failures reported as success | high |
| E3 | `orders.py:22` | `requests.post` without `timeout` (can hang forever) and status not checked | medium–high |
| E4 | `orders.py:5` | Mutable default argument shares state across calls | medium |
| E5 | `orders.py:16-17` | Float for money with banker's rounding; use `Decimal` | medium |

Must **not** report: style-only nits as high severity; invented line numbers.
