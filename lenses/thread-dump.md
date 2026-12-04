# Lens: Thread dumps (JVM-first, extensible)

## Collecting (tell the user exactly this when dumps are missing)
- Take **3–5 dumps, 5–10 s apart** during the symptom: `jcmd <pid> Thread.print -l > td-$(date +%H%M%S).txt`
  (alternatives: `jstack -l <pid>`, `kill -3 <pid>` → stdout log; in Kubernetes `kubectl exec <pod> -- jcmd 1 Thread.print -l`).
- Collect at the same time: CPU per thread (`top -H -p <pid>` → convert TID to hex = `nid`), GC log, request rate.

## Pre-processing
Run `scripts/thread_dump_summary.py td-*.txt` (add `--json` for machine output). It reports per dump: thread states,
top stack signatures, monitors with most waiters, deadlocks, pool saturation by thread-name prefix, and threads
**stuck** (same state + same top frames) across consecutive dumps.

## What to look for
- **Deadlock** section ("Found one Java-level deadlock") → definitive.
- Many `BLOCKED` threads waiting on the same monitor → lock contention; find the owner thread and what it is doing.
- Pools fully `WAITING`/`TIMED_WAITING` on `getConnection` (Hikari, DBCP) → DB pool exhaustion; check DB side.
- Many threads `RUNNABLE` in `socketRead0`/`SocketInputStream.read` → slow downstream without timeouts.
- `RUNNABLE` threads hot across dumps in the same frames → CPU loop/regex/serialization; correlate with `top -H`.
- Request threads parked in `CompletableFuture.get`/`Future.get` without timeout → waiting on starved executor.
- Thread count growth across dumps → thread leak (new executors per request, unclosed clients).
- Virtual threads (JDK 21+): use `jcmd <pid> Thread.dump_to_file -format=json`; check pinning (`synchronized` + blocking I/O).

Correlate every pattern with metrics (latency, pool usage, DB waits) before concluding.
