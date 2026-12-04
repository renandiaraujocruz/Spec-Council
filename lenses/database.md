# Lens: Database telemetry (database MCP or exports)

**Read-only.** Allowed: SELECT on catalog/statistics views, `EXPLAIN` (no `ANALYZE` on statements that write;
avoid `ANALYZE` on heavy reads in production unless the brief allows). Always `LIMIT` results and bound time windows.

## What to check
1. **Top queries** by total time, mean time, calls, rows — in the incident window vs baseline.
   - PostgreSQL: `pg_stat_statements`; Oracle: `V$SQL`/AWR/ASH; SQL Server: Query Store / `sys.dm_exec_query_stats`; MySQL: `performance_schema.events_statements_summary_by_digest`.
2. **Waits & locks**: who blocks whom, wait events, lock types, long transactions, idle-in-transaction sessions.
   - PostgreSQL: `pg_stat_activity` + `pg_blocking_pids()`, `pg_locks`; Oracle: `V$SESSION` (blocking_session, event); SQL Server: `sys.dm_os_waiting_tasks`.
3. **Connections**: total vs max, per application/user, states — compare with the app's pool size × instances.
4. **Plans**: for the top offenders, `EXPLAIN` and check seq/full scans on large tables, bad cardinality estimates,
   missing/unused indexes, plan changes after statistics/deploy.
5. **Growth & maintenance**: table/index size growth, bloat, stale statistics, vacuum/analyze history, replication lag.
6. **Resource**: CPU, IO latency, buffer cache hit ratio, temp usage/spills.

## Correlate
App pool pending ↑ + DB active sessions flat → pool too small or connections leaked in app.
App pool pending ↑ + DB waits on locks ↑ → contention/long transactions. DB CPU ↑ + one query dominating → plan regression.
