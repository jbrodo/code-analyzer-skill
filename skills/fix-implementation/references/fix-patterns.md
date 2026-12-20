# Fix patterns by defect class

Each entry: the standard remedy, then the pitfalls that make a "fix" wrong. Language-specific shapes are in `languages/<lang>.md` → *Idiomatic fixes*.

## Injection (SQL, NoSQL, command, path, template, LDAP, XPath, header)
- **Remedy:** separate code from data. Parameterized queries / prepared statements; argument arrays for processes (no shell); resolve and prefix-check paths against an allowed base; context-aware auto-escaping templates; allow-list for identifiers (table/column names, sort fields) that cannot be parameterized.
- **Pitfalls:** hand-written escaping; block-lists of characters; validating after concatenation; forgetting second-order injection (data stored safely then used unsafely later).

## Cross-site scripting
- **Remedy:** encode on output for the context (HTML body, attribute, JS, URL, CSS); use the framework's auto-escaping; set text with `textContent`-style APIs; sanitize with a maintained library (e.g. DOMPurify) only when HTML input is a requirement; add CSP as defence in depth.
- **Pitfalls:** sanitizing on input only; encoding for the wrong context; marking strings "safe" after concatenation.

## Broken access control
- **Remedy:** enforce authorization server-side on every entry point, close to the data access (check ownership/tenant of the object, not just the role); deny by default.
- **Pitfalls:** hiding UI buttons; checking only on list endpoints but not on get/update/delete by id (IDOR); trusting client-sent user ids.

## Secrets and crypto
- **Remedy:** move secrets to a secret manager / env injected at runtime and **rotate** the exposed one; use vetted high-level libraries (libsodium, platform crypto), modern algorithms (AES-GCM, ChaCha20-Poly1305, SHA-256+, Argon2id/bcrypt/scrypt for passwords), CSPRNG for tokens.
- **Pitfalls:** deleting the secret from the latest commit only (it remains in history); custom crypto; reused nonces/IVs.

## Null / absent values
- **Remedy:** decide the contract: if absence is legal, model it in the type (`Optional`, `T | None`, `?`) and handle it at the call site; if illegal, validate at the boundary and fail fast with a clear error.
- **Pitfalls:** sprinkling null checks deep inside (masks the real source); substituting a default that silently produces wrong results.

## Error handling
- **Remedy:** catch the specific error where you can do something about it (retry, fallback, translate to a domain error, add context); otherwise let it propagate. Preserve the cause chain. Log once, at the boundary.
- **Pitfalls:** catch-all-and-continue; logging and rethrowing at every level (duplicate logs); converting errors into `null`/`false` that callers ignore.

## Resource leaks
- **Remedy:** scoped acquisition (`with`, try-with-resources, `using`, `defer`, RAII, `ensure`) so release happens on every path; pools for expensive resources; one shared client per process for HTTP/DB.
- **Pitfalls:** releasing only on the success path; closing in `finally` a resource that may never have been opened.

## Race conditions and concurrency
- **Remedy (pick the least complex that works):** remove sharing (immutability, message passing, per-request state) → atomic operations (`compare-and-set`, `computeIfAbsent`, `UPDATE … SET x = x + 1`, DB unique constraints / upserts) → locks with a fixed ordering and the smallest critical section → optimistic concurrency with version columns.
- **Pitfalls:** adding `sleep`; locking around only the write of a check-then-act; holding locks across I/O or `await`; double-checked locking without proper memory semantics.

## Idempotency and retries
- **Remedy:** idempotency keys for externally triggered operations; make handlers safe to replay (upsert, "already done" check under constraint); retries with exponential backoff + jitter, capped, only for transient errors; timeouts on every remote call.
- **Pitfalls:** retrying non-idempotent operations; retry storms; retrying on 4xx/validation errors.

## Numeric errors
- **Remedy:** decimal types or integer minor units for money; explicit rounding mode; checked/saturating arithmetic or wider types where overflow is possible; units in names/types (`timeout_ms`, `Duration`).
- **Pitfalls:** epsilon comparisons for money; converting to float "just for display" then back.

## Boundary / off-by-one
- **Remedy:** use half-open ranges `[start, end)`; iterate collections directly instead of by index; add tests for 0, 1, n−1, n, n+1 and empty.
- **Pitfalls:** fixing one side of the boundary and breaking the other.

## Time and dates
- **Remedy:** store and compute in UTC with time-zone-aware types; convert at the presentation edge; inject a clock; use calendar APIs for "add one month/day".
- **Pitfalls:** adding 86 400 seconds for "tomorrow" (DST); parsing without explicit format/zone.

## Performance (N+1, hot loops, unbounded memory)
- **Remedy:** batch or eager-load (JOIN, `IN (...)`, DataLoader); hoist invariant work out of loops; pick a better data structure (set/map lookups instead of list scans); stream/paginate large data; add bounded caches with eviction.
- **Pitfalls:** optimising without a measurement; caching without invalidation; eager-loading everything.

## Async misuse
- **Remedy:** await every task or explicitly supervise it (task groups, structured concurrency); move blocking work off the event loop/thread pool; propagate cancellation tokens/contexts.
- **Pitfalls:** blocking on async results (`.Result`, `runBlocking`, `asyncio.run` inside a loop); fire-and-forget without error handling.

## Flaky tests
- **Remedy:** remove the source of non-determinism (fake clock, fixed seed, isolated state, deterministic ordering, waiting on conditions not durations).
- **Pitfalls:** adding retries or longer sleeps to the test; marking it skipped.
