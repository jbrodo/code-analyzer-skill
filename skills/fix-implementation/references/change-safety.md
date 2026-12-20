# Change safety checklist

Before presenting a fix, go through the items that apply.

## Callers and contracts
- [ ] Every call site of changed functions found (`rg -n "<name>\("`, IDE "find references", `git grep`), including reflection/DI/config-based wiring and other services that call this API.
- [ ] Behaviour change for existing callers documented (new exceptions, stricter validation, different return values, ordering).
- [ ] Public API/ABI/SDK changes follow semantic versioning; deprecate before removing.

## Data and schema
- [ ] DB migrations backward compatible with the currently deployed code (expand → migrate → contract); reversible or with a documented rollback.
- [ ] Large-table migrations non-blocking (online index creation, batched backfills).
- [ ] Serialized formats (JSON payloads, events, caches, files) readable by both old and new versions during rollout.

## Runtime
- [ ] Config/env var additions have safe defaults and are documented.
- [ ] New dependencies justified, pinned, licence-compatible, without known vulnerabilities.
- [ ] Performance impact considered for hot paths (allocations, queries, locks).
- [ ] Observability: errors logged with context; metrics/alerts still meaningful.

## Rollout
- [ ] Risky behaviour changes behind a feature flag or staged rollout when the project supports it.
- [ ] Rollback is possible by reverting the change (no one-way data transformation without backup).

## Security
- [ ] The fix does not widen permissions, disable checks, or log sensitive data.
- [ ] Exposed secrets rotated, not only removed.
