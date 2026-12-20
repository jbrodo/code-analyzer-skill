# Expected findings — java-account

Skill: `code-analysis` (assume the service is a shared Spring singleton called from many request threads).

| Id | Location | Finding | Severity |
|---|---|---|---|
| E1 | `AccountService.java:6,13-19` | Non-thread-safe `HashMap` and check-then-act in `withdraw`: concurrent withdrawals can overdraw (lost update) | critical |
| E2 | `AccountService.java:9-10` | NPE on first deposit: `balances.get(id)` returns null | high |
| E3 | `AccountService.java:8,10` | `new BigDecimal(double)` introduces binary rounding errors; take `BigDecimal`/use `BigDecimal.valueOf` | high |
| E4 | `AccountService.java:23` | `BigDecimal.equals` compares scale (`0.00` ≠ `0`); use `compareTo` / `signum()` | medium |
| E5 | `AccountService.java:8,13` | No validation of negative amounts | medium |
