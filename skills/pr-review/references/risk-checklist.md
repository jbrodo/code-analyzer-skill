# Merge risk checklist

Go through the categories the diff touches (the tags from `scripts/diff_risk.py` point to them). Each item is a question; the evidence column says what answers it. A "no" or "can't tell" with a realistic trigger is a finding; a "can't tell" without one is a question to the author.

## 1. Behaviour change and intent

| Question | Evidence |
|---|---|
| Does the diff do what the title, description and issue say, and nothing more? | Intent sentence vs. list of changed behaviours |
| What do existing inputs produce now that they did not before (return value, exception, side effect, status code, message)? | Old vs. new code read side by side on 2–3 concrete inputs |
| Was a guard, validation, check or `else` branch removed or weakened? | `-` lines with `if`, `assert`, `raise`, `return`, `throw`, validation calls |
| Did a default change (parameter, config, timeout, page size, sort order, encoding, timezone, rounding)? | Changed literals and default arguments |
| Are units, types or precision unchanged (cents vs. units, seconds vs. ms, float for money, int overflow, nullable now)? | Signatures and conversions in the hunk |

## 2. Contracts and compatibility

| Contract | What breaks it | Check |
|---|---|---|
| Public function / library API | renamed, removed or reordered parameter; new required parameter; changed return type or exception | `git grep` callers outside the diff; semver of the package |
| HTTP / gRPC / GraphQL API | removed field or route, new required field, changed status code or error shape, auth requirement changed | OpenAPI/proto diff, clients, mobile apps that cannot update at once |
| Events, messages, queues | changed schema or topic, removed field, changed key (partitioning, ordering) | Consumers and producers in other services; schema registry compatibility |
| Database schema | column dropped/renamed, type narrowed, `NOT NULL` without default, unique index on existing data | Code still reading the old column during rolling deploy |
| Config and env | renamed or removed key, new required key, changed meaning | Deploy manifests, `.env.example`, Helm values, docs |
| CLI, files, URLs | changed flag, output format consumed by scripts, file layout, permalink | Scripts, cron jobs, docs, bookmarks |

A breaking change is acceptable only with a migration path: versioning, a deprecation period, both shapes accepted during the rollout, or a coordinated release that the PR names.

## 3. Data and migrations

- Does the migration lock a large table (adding an index without `CONCURRENTLY`/online DDL, rewriting a column type, adding a column with a volatile default on old engines)? How big is the table in production?
- Is it safe under a **rolling deploy**: can the old code run against the new schema and the new code against the old schema? Expand → migrate → contract in separate releases is the safe shape.
- `NOT NULL` column without default on a table with rows: fails or needs backfill.
- Dropped column or table: is the data still needed (reports, reconciliation, audit, legal retention)? Is there a backup?
- Does `downgrade`/rollback exist and restore the data, or only the shape? Irreversible migrations need an explicit plan.
- Backfills: batched, idempotent, resumable, throttled? Run inside the request path or a job?
- Data written by the new code: can the old code read it if you roll back?

## 4. Security

Trace every new input to every new sink in the diff (details in the language guides' *Security pitfalls*):
- New entry point (route, handler, consumer, CLI command): does it have the same **authentication and authorization** as its neighbours? Can user A reach user B's data by changing an id (IDOR)?
- Untrusted data into SQL, shell, file paths, templates/HTML, redirects, deserializers, `eval`, regexes, LDAP/XPath: parameterised or escaped?
- Secrets, tokens or keys added in code, config, tests or fixtures; secrets or PII added to logs, errors, analytics.
- Crypto, randomness, TLS verification, CORS, cookies, CSRF, security headers changed or disabled.
- Permissions widened: IAM policies, file modes, CI tokens (`permissions:` in workflows), `pull_request_target`, container `privileged`/root.

## 5. Concurrency and async

- New shared mutable state (globals, caches, singletons, class fields) touched from threads, goroutines, async tasks or multiple workers.
- Check-then-act on the database or the file system without a lock, a transaction or a unique constraint (double refund, double booking, lost update).
- Missing `await`, fire-and-forget tasks without error handling, blocking calls in an event loop.
- Lock order, held locks across I/O, new `select`/channel patterns that can deadlock or leak goroutines.

## 6. Error handling and resilience

- Broad `catch`/`except` that hides failures, or swallows a value later used as if set (e.g. a variable assigned only in `try`).
- Retries: bounded, with backoff and jitter, and **only around idempotent operations** (a retried payment, email or write without an idempotency key duplicates it).
- Timeouts on every new network call; behaviour when the dependency is down or slow.
- Partial failure: external call succeeds then local commit fails (or the reverse). Is there an outbox, compensation or reconciliation?
- Resources closed on every path (files, connections, transactions, locks).

## 7. Performance at scale

Report only when realistic sizes make it matter: N+1 queries in a loop, unpaginated queries on growing tables, new full scans without an index, work moved into a hot path, unbounded memory (loading all rows, unbounded caches), synchronous calls added to a latency-sensitive request.

## 8. Dependencies and supply chain

- New dependency: is it maintained, licensed compatibly, needed (or is it a one-liner)? Pulled from the expected registry?
- Version changes in the lockfile: intended? A **downgrade**, a major bump, or a lockfile-only change without the manifest needs a reason.
- Known vulnerabilities: run the project's audit tool if present (`npm audit`, `pip-audit`, `cargo audit`, `govulncheck`, `bundle audit`, OWASP dependency-check). Do not quote CVEs you did not see.
- CI actions or base images pinned to a tag or SHA; install scripts (`postinstall`) added.

## 9. Tests

- Is the new or changed behaviour covered by a test that would **fail without the change**? Look for tests of the edge cases the change introduces.
- Were tests deleted, skipped (`skip`, `xit`, `@Disabled`, `t.Skip`), loosened (weaker assertions, broader mocks, higher tolerances) or updated to match a behaviour change that may be a bug?
- Do the tests mock exactly the part that changed (so they cannot catch the defect)?
- Flaky patterns added: sleeps, real time, real network, order dependence, shared fixtures.

## 10. Deploy, rollout and rollback

- Can this be merged and deployed on its own, or does it need another PR, a config change, a migration or a different service first? Is the order written down?
- Behind a feature flag where the blast radius is large? Is the flag's default safe?
- Can it be rolled back by reverting the commit, or does data or a schema change make revert unsafe?
- Infrastructure and CI changes: what runs differently on merge (deploy jobs, environments, secrets exposure to forks)?

## 11. Observability

New failure modes have a log line, metric or alert that would tell on-call what happened; log levels sensible; no secrets or PII in new logs; IDs needed to correlate are logged.

## 12. Scope and hygiene

Debug output, commented-out code, TODOs without an issue, unrelated refactors or formatting mixed with behaviour changes (they hide the real diff: suggest splitting), generated files committed by mistake, large binary files.
