# Smell and security check — app/ (full mode)

## Summary
Gate: **FAIL** (SI1 is critical).

### SI1 — SQL injection in order lookup · critical · confirmed · CWE-89 · OWASP A03:2021 / A05:2025
- **Where:** `app/storage/repo.py:11` (OrderRepository.find)
- **Source → sink:** `order_id` from `app/api/routes.py:7` into an f-string query.

### AS1 — Cyclic dependency core → storage → billing → core · medium · confirmed
- **Where:** `app/billing/invoice.py:1`, `app/core/services.py:1`, `app/storage/repo.py:3`

## Code smells
| Id | Where | Smell | Metric | Severity | Cost | Refactoring |
|---|---|---|---|---|---|---|
| CS1 | `app/core/services.py:15-19` | Feature envy | uses 4 collaborators | low | changes with every billing rule | move close() to billing |
