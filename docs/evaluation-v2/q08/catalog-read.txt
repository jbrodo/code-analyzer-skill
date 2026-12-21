# Bottleneck catalog

Each entry: how it shows up in measurements, how to confirm it, the usual remedy and the pitfalls of the remedy. Report a bottleneck only with evidence from a profile, a plan, a count or a measurement; a pattern in the code is a lead, not a finding.

## Algorithmic and data structures
| Pattern | Signal | Remedy | Pitfalls |
|---|---|---|---|
| Nested loops over the same or related collections (O(n²)) — join by scanning, dedupe with `list.contains`, `indexOf` in a loop | time grows quadratically: double the input, ×4 time; profile dominated by one inner loop | index once with a hash map / set (O(n)); sort + merge; use the database join | memory for the index; order of results; equality and hashing semantics of keys |
| Linear search in a hot path (`list.contains`, `Array.includes`, `in list`) | same | `set` / `HashSet` / `Map` | mutable keys in hash sets |
| Repeated work on unchanged input (recompute in a loop, re-parse, re-compile regex, re-read config) | same function called many times with the same arguments | hoist out of the loop, compile once, memoize | stale memo when the input can change; unbounded memo growth |
| String building by repeated concatenation in a loop | allocation profile dominated by strings; quadratic in some runtimes | `StringBuilder`, `strings.Builder`, `''.join`, array + join | none significant |
| Wrong collection: removal from the head of an array, `LinkedList` random access, sorted insert into a list | profile in collection internals | deque, heap, tree map, appropriate structure | iteration order changes |
| Sorting or full scans to find top-k / min / max | `sort` dominates | heap / `nth_element` / single pass | stability of order |
| Exceptions used for control flow in a hot loop | profile shows exception construction / stack capture | test the condition first | none |

## CPU
| Pattern | Signal | Remedy | Pitfalls |
|---|---|---|---|
| Hot function dominating the CPU profile | flame graph: one wide tower | algorithm first; then cheaper operations, fewer allocations, vectorized or native libraries (NumPy, `Span<T>`, SIMD) | readability; correctness at edges |
| Serialization / parsing heavy (JSON, XML, regex) | profile in encoder/decoder | faster library, streaming parser, avoid round trips through text, send less data | format compatibility |
| Logging in hot paths (string formatting even when the level is off, synchronous appenders) | profile in logging framework | lazy / parameterized logging, level guards, async appender | lost logs on crash with async appenders |
| Reflection, dynamic dispatch, boxing in tight loops | profile in reflection / boxing | cache reflective lookups, generics specialized for primitives | complexity |
| Catastrophic regex backtracking | CPU spikes on specific inputs | rewrite pattern, possessive/atomic groups, RE2-style engine, input length limit | changed matching semantics |
| Busy waiting / polling loops | CPU used while idle | blocking waits, events, condition variables | missed wake-ups |

## Memory and garbage collection
| Pattern | Signal | Remedy | Pitfalls |
|---|---|---|---|
| Loading whole datasets into memory (`fetchall`, `readAll`, `ToList()` on large queries) | peak RSS proportional to data; OOM on big inputs | stream, paginate with keyset, iterate cursors, process in chunks | holding a cursor or transaction open for long |
| High allocation rate in hot paths | GC time high, allocation profile | reuse buffers, pools, avoid intermediate collections, value types | pooled objects leaking state between uses |
| Leaks: growing caches without bounds, listeners never removed, static collections, closures capturing large objects | heap grows across requests; retained size in heap dump | bounded cache (LRU, TTL), weak references, unsubscribe | eviction storms |
| Large object copies (passing big structs by value, copying slices/arrays, defensive copies) | allocation profile; memcpy in CPU profile | references, views, slices, `Span`, move semantics | aliasing bugs |
| GC configuration mismatched to workload | long pauses in GC logs | right-size heap, choose collector, reduce allocation first | tuning hides the real cause |

## I/O, file system and network
| Pattern | Signal | Remedy | Pitfalls |
|---|---|---|---|
| Chatty remote calls (one call per item) | many short spans; wall time ≫ CPU time | batch APIs, bulk endpoints, request coalescing | partial failures inside a batch |
| Sequential independent calls | spans in a staircase | run concurrently with a limit (`asyncio.gather` with semaphore, `Promise.all` with pool, `errgroup`) | overload of the downstream; error propagation |
| Missing timeouts and retries without backoff | tail latency equals the slowest dependency; retry storms | timeouts on every call, exponential backoff with jitter, circuit breaker | retries on non-idempotent operations |
| No connection pooling / reuse (new HTTP client or DB connection per request) | TLS handshake and connect time in traces | shared client, pool sized to the workload | pool exhaustion; stale connections |
| Unbuffered or small-chunk file I/O | many syscalls (`strace -c`) | buffered readers/writers, larger chunks, `mmap` where appropriate | memory use |
| Blocking calls in async code or event loops | event-loop lag; all requests slow together | async client, run in a thread pool | thread pool exhaustion |
| Large payloads: over-fetching fields, no compression, no pagination | bytes transferred; serialization time | select needed fields, compress, paginate, cache headers | API compatibility |

## Concurrency
| Pattern | Signal | Remedy | Pitfalls |
|---|---|---|---|
| Lock contention (one global lock, synchronized hot methods) | threads blocked in lock profile; CPU low but throughput flat | narrower critical sections, sharded locks, lock-free structures, read-write locks | new races; deadlocks |
| Pool too small or too large (threads, DB connections, workers) | queueing time in traces; or context switching and DB overload | size by measurement (Little's law: concurrency = throughput × latency) | moving the bottleneck to the database |
| False sharing, cache-line ping-pong | scaling stops with more cores | padding, per-thread accumulators | memory use |
| Work not parallelized where it is CPU-bound and independent | one core busy | parallel streams, worker pools, `rayon`, multiprocessing | shared state; ordering; GIL in CPython for threads |

## Database (details in `database-performance.md`)
| Pattern | Signal | Remedy |
|---|---|---|
| N+1 queries | query count grows with result size; many identical queries with different ids | eager loading / join, `IN` batch, data loader |
| Missing or unusable index | sequential / full scan on a large table with a selective filter; rows read ≫ rows returned | composite index matching filter + sort; make predicates sargable |
| Non-sargable predicates | function on the column, leading wildcard `LIKE '%x'`, implicit casts, `OR` across columns | rewrite predicate, expression index, full-text index |
| Fetching too much | `SELECT *`, no `LIMIT`, offset pagination on deep pages | select columns, keyset pagination |
| Bad estimates | estimated rows far from actual rows in the plan | update statistics, extended statistics, rewrite |
| Lock waits and long transactions | lock wait time, blocked sessions | shorter transactions, consistent lock order, right isolation, `SKIP LOCKED` for queues |
| Writes one row at a time | many single-row inserts/updates | bulk insert, `COPY`, batch statements, upsert |

## Caching
Use a cache only after the work itself cannot be reduced. Every cache needs: a key that includes everything the result depends on (user, locale, permissions, version), an invalidation or TTL, a size bound, behaviour on miss under load (stampede protection, request coalescing) and a metric for the hit rate. Caching per-user or permission-dependent data under a shared key is a security bug.

## Frontend and client
| Pattern | Signal | Remedy |
|---|---|---|
| Large JavaScript bundles | bundle analyzer; long parse/compile in performance panel | code splitting, tree shaking, remove heavy dependencies |
| Unnecessary re-renders | React Profiler / framework devtools | memoization, stable props, state colocation |
| Layout thrashing (read layout, write style in a loop) | forced reflow warnings | batch reads and writes, `requestAnimationFrame` |
| Unoptimized images and fonts | network panel, Core Web Vitals (LCP, CLS, INP) | modern formats, sizes, lazy loading, preload critical resources |
| Request waterfalls | network panel staircase | parallel fetch, preload, server-side aggregation |
