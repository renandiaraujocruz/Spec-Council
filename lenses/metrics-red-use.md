# Lens: Application metrics — RED / USE (Grafana MCP or exports)

## Method
- **RED** per service/endpoint: **R**ate (req/s), **E**rrors (rate and %, by status/exception), **D**uration (p50/p95/p99, not averages).
- **USE** per resource (CPU, memory, GC, threads, connection pools, queues, disk, network):
  **U**tilization, **S**aturation (queue length, waiters, throttling), **E**rrors.
- Always: incident window vs **baseline** window; same panel, same step. Mark deploys/config changes (annotations).

## Using a Grafana MCP (read-only)
1. Discover: list/search dashboards and datasources relevant to the service; prefer existing curated dashboards.
2. Query with explicit `from/to` and a sensible step; record every query (expression + window) in the report.
3. Typical JVM/Spring signals (names vary by exporter — discover before assuming):
   `http_server_requests_seconds_*`, `jvm_memory_used_bytes`, `jvm_gc_pause_seconds_*`, `jvm_threads_*`,
   `hikaricp_connections_{active,pending,timeout_total}`, `process_cpu_usage`, `executor_*`, container CPU throttling.
4. Look for leading indicators: which metric moved **first**? (pool pending ↑ before latency ↑ → DB/pool; GC pause ↑ before latency ↑ → memory).
5. Check alerts/annotations and logs (Loki) / traces (Tempo) for the same window when available.

## Pitfalls
Averages hide tails; rates over long steps hide spikes; dashboards may filter instances — check all pods; clock skew between sources.
