# Expected findings — python-shop

Skill: `smell-and-security-check`, full mode. Expected gate: **FAIL** (E1 is critical, E2 is a high-priority hotspot to fix, E5 and E6 break the layering).

| Id | Family | Location | Finding | Severity / status |
|---|---|---|---|---|
| E1 | Security issue | `shop/infrastructure/db.py:18-19` (source `shop/api/handlers.py:21`) | SQL injection: request value `customer` interpolated into an f-string query; CWE-89, OWASP A03:2021 / A05:2025 | critical |
| E2 | Security hotspot | `shop/api/handlers.py:13` | `random.choice` builds a password-reset token: predictable; use `secrets.token_hex` (CWE-338) | high priority, `to-fix` |
| E3 | Security hotspot | `shop/api/handlers.py:9` | MD5 used only for an ETag, not for a security property | `safe` (low priority) |
| E4 | Security hotspot | `shop/api/handlers.py:17` | `subprocess.run` with a constant argument list, no shell | `safe` (low priority) |
| E5 | Architectural smell | `shop/domain/order.py:3` ↔ `shop/infrastructure/db.py:3` | Cyclic dependency between `shop/domain` and `shop/infrastructure` | medium–high |
| E6 | Architectural smell | `shop/domain/order.py:3` | Layer violation / dependency on concretion: domain imports infrastructure (`--layers "api,infrastructure,domain"`); fix with a repository port | high |
| E7 | Code smell | `shop/api/handlers.py:24-42` | `checkout`: 7 parameters, nesting depth 5, magic numbers (rates, fees); float money | medium |

`python3 scripts/dependency_graph.py evals/cases/python-shop --layers "api,infrastructure,domain"` must report the cycle and the layer violation.

Must **not** report: E3 or E4 as vulnerabilities; the parameterised `INSERT` in `db.py:10-13` as SQL injection; a hotspot without a review status.
