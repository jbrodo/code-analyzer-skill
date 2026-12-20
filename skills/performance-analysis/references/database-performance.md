# Database performance and slow queries

## 1. Find the slow queries
Start from what the database measured, not from reading SQL.

| Engine | Where the slow queries are | Query plan |
|---|---|---|
| PostgreSQL | `pg_stat_statements` (order by `total_exec_time` and by `mean_exec_time`), `log_min_duration_statement`, `auto_explain` | `EXPLAIN (ANALYZE, BUFFERS, VERBOSE) …`; `EXPLAIN (FORMAT JSON)` for tools |
| MySQL / MariaDB | slow query log (`long_query_time`), `performance_schema.events_statements_summary_by_digest`, `sys.statements_with_full_table_scans`, `pt-query-digest` | `EXPLAIN FORMAT=TREE`, `EXPLAIN ANALYZE` (8.0.18+), `ANALYZE` (MariaDB) |
| SQL Server | Query Store, `sys.dm_exec_query_stats`, Extended Events | actual execution plan, `SET STATISTICS IO, TIME ON` |
| Oracle | AWR / ASH reports, `V$SQL`, SQL Monitor | `DBMS_XPLAN.DISPLAY_CURSOR(format => 'ALLSTATS LAST')` with `GATHER_PLAN_STATISTICS` |
| SQLite | timing in the application, `.timer on` in the shell | `EXPLAIN QUERY PLAN …` |
| MongoDB | profiler (`db.setProfilingLevel`), slow operation log | `.explain("executionStats")`: `totalDocsExamined` vs `nReturned`, `COLLSCAN` vs `IXSCAN` |
| Elasticsearch / OpenSearch | slow log | `"profile": true` in the search request |
| Redis | `SLOWLOG GET`, `LATENCY DOCTOR` | big keys (`--bigkeys`), O(n) commands like `KEYS`, `SMEMBERS` on large sets |

From the application side: ORM query logging (Django `connection.queries` / `django-debug-toolbar`, SQLAlchemy `echo=True` or events, Hibernate `show_sql` + statistics, Entity Framework logging, ActiveRecord logs, Prisma `log: ['query']`), APM database spans, and **query count per request**.

Rank queries by **total time** (calls × mean) for system load and by **mean / p95 time** for user-facing latency. A 2 ms query run 50,000 times per minute matters more than a 3 s report run once a day.

## 2. Read the plan
- Run the plan on **production-like data and statistics**. Plans on small dev databases are often different.
- `EXPLAIN ANALYZE` executes the statement: for `INSERT`/`UPDATE`/`DELETE` wrap it in a transaction and roll back, and never run it on production without permission.
- Look for, in order:
  1. **The node with the largest actual time** (inclusive time minus children). That is the bottleneck.
  2. **Estimated vs actual rows** off by 10× or more: the optimizer chose the plan on wrong numbers. Fix the statistics first (`ANALYZE`, `UPDATE STATISTICS`, histograms, extended statistics on correlated columns).
  3. **Rows read vs rows returned**: a scan reading millions of rows to return ten means a missing or unusable index.
  4. **Sequential / full table scans** on large tables with a selective filter; **nested loops** with a large outer side; **sorts or hashes spilling to disk** (`external merge`, `Sort Method: external`, `Using temporary; Using filesort`, spill warnings).
  5. **Buffers / logical reads**: high shared reads mean cold cache or too much data touched.
- Quote the relevant plan lines in the report, with actual time and rows.

## 3. Common causes and fixes
| Cause | Evidence | Fix | Watch out |
|---|---|---|---|
| **N+1 queries** | one query for the list, then one per row; count grows with page size | eager load (`select_related`/`prefetch_related`, `joinedload`/`selectinload`, `JOIN FETCH`/entity graphs, `Include`, `includes`/`preload`), a single `WHERE id IN (…)`, data loader for GraphQL | cartesian explosion when eager loading several collections with joins: prefer separate `IN` queries |
| **Missing index** | full scan with a selective predicate; rows removed by filter ≫ rows returned | index on the filter columns; composite index with equality columns first, then range, then sort columns; covering index (`INCLUDE`) for hot read paths | each index slows writes and uses space; check existing indexes for a usable prefix before adding; build concurrently / online on large tables |
| **Index not used** | index exists but plan scans | make the predicate sargable: no function on the column (`WHERE created_at >= '2024-01-01'` instead of `YEAR(created_at) = 2024`), no leading wildcard, matching types and collations (no implicit cast), split `OR` into `UNION ALL` when needed, expression or partial index | low selectivity columns (booleans, status with few values) rarely benefit from a plain index |
| **Fetching too much** | `SELECT *`, wide rows, large `OFFSET` | select only needed columns; `LIMIT`; keyset (seek) pagination `WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT 50` | keyset needs a stable, unique sort key |
| **Aggregates over large tables on each request** | `COUNT(*)`, `SUM` scanning millions of rows | summary table, materialized view, incremental counters, approximate counts | freshness and refresh cost |
| **Correlated subqueries** executed per row | subplan executed N times | rewrite as join or lateral join with an index, or window function | result duplicates when rewriting to joins |
| **Bad plan from wrong estimates** | estimated vs actual rows differ by orders of magnitude | refresh statistics, extended statistics, rewrite, as last resort hints | hints freeze a plan that may become wrong as data grows |
| **Parameter sniffing / generic plans** | same query fast or slow depending on the first parameters | `OPTION (RECOMPILE)` on the query (SQL Server), `plan_cache_mode` (PostgreSQL), separate queries for skewed values | compile cost |
| **Row-by-row writes** | many single-row `INSERT`/`UPDATE` in a loop, each in its own transaction | batch statements, multi-row `VALUES`, `COPY` / bulk APIs, one transaction per batch | very large transactions hold locks and bloat logs: chunk them |
| **Lock contention and long transactions** | lock waits, `idle in transaction`, deadlocks | short transactions, no network calls inside transactions, consistent lock order, `SELECT … FOR UPDATE SKIP LOCKED` for job queues, optimistic concurrency | changes in isolation semantics |
| **Connection overhead** | connect time in traces; too many connections | pool (PgBouncer, HikariCP, built-in pools) sized by measurement | transaction-pooling mode breaks session features |
| **Large `IN` lists or ORM-generated monster queries** | parse/plan time high; plan cache bloat | temporary table or array parameter (`= ANY($1)`), simpler query | — |

## 4. Verify a query change
- Before: plan with actual time, rows and buffers; execution time over several runs (median); queries per request.
- After: same statement, same parameters, same data. Compare plan shape, the bottleneck node, execution time, rows read and buffers. Record both plans in the report.
- For several runs use `python3 scripts/bench_compare.py compare before.txt after.txt` with one execution time per line, or wrap the query in a small script and use `bench_compare.py run`.
- Check write cost for new indexes: insert/update throughput on the table, index size (`pg_relation_size`, `sys.dm_db_index_physical_stats`).
- Add a regression guard where possible: a test asserting the number of queries per request, or a plan check in a test on seeded data.

## 5. Migrations on large tables
Index creation and schema changes can lock tables for a long time. Propose them, do not run them on shared systems:
- PostgreSQL: `CREATE INDEX CONCURRENTLY` (not inside a transaction).
- MySQL: online DDL (`ALGORITHM=INPLACE, LOCK=NONE`) or `gh-ost` / `pt-online-schema-change`.
- SQL Server: `WITH (ONLINE = ON)` where the edition allows it.
- Always provide the rollback (drop index) and the expected size and build time.
