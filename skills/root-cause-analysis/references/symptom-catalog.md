# Symptom → likely causes

Start with the most likely cause for the language in scope, but confirm with evidence.

| Symptom | Likely causes (check in this order) |
|---|---|
| Null/None/undefined/nil dereference | Missing/empty lookup result; optional field absent in some inputs; initialization order (field used before set, `lateinit`, async not resolved); deserialization defaults |
| Works locally, fails in CI/prod | Env vars/config/secrets differ; dependency versions (lock file not used); time zone/locale; file paths/case sensitivity; permissions; network egress; data volume; parallelism |
| Intermittent / flaky failure | Race condition; test order dependence; real clock/time; external service; random seed; resource exhaustion (see rca-techniques.md) |
| Wrong number in output | Integer vs float division; overflow/truncation; rounding mode; float for money; double counting from joins/fan-out; unit mismatch (ms/s, cents/euros); time zone shifting dates |
| Off by one item/day/page | `<` vs `<=`; inclusive vs exclusive ranges; 0- vs 1-based indexing; DST day length; pagination without stable ordering |
| Duplicate records / actions | Non-idempotent retries; at-least-once message delivery; double-submit; missing unique constraint; race in check-then-insert |
| Lost update / stale data | Read-modify-write without lock or version check; cache not invalidated; replica lag; stale closure (React) |
| Hang / timeout | Deadlock (lock ordering); missing timeouts on I/O; blocking call in async/event loop; unbounded retry; waiting on channel/queue no one writes to; connection pool exhausted (leak) |
| Memory grows until crash | Unbounded cache/collection; listeners not removed; leaked goroutines/tasks/threads; large objects retained by closures; reading whole files/responses into memory |
| CPU spike | Infinite/accidentally quadratic loop; catastrophic regex backtracking; busy wait; GC thrash; hot retry loop |
| "Too many open files" / connection errors | Files/sockets/DB connections not closed on error paths; new HTTP client per request |
| Encoding garbage (�, Ã©) | Bytes decoded with wrong charset; double encoding; DB/connection charset mismatch; BOM |
| Permission denied / 401 / 403 | Wrong identity/role in env; token expired/clock skew; missing scope; file mode/umask; SELinux/AppArmor; CORS (browser) |
| Crash only in release/optimized build | Undefined behaviour (C/C++), integer overflow semantics (Rust release wraps), stripped reflection metadata (Android R8/ProGuard), timing changes exposing races |
| Behaviour changed after dependency upgrade | Breaking change in changelog; changed defaults; transitive dependency drift; deprecated API removed — diff the lock file |
| Data corruption after deploy | Migration ran partially or out of order; old and new code versions running concurrently with incompatible schemas; serialization format change |
