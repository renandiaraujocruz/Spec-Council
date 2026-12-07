# Lens: Runtime evidence (tool-agnostic)

How to reason about evidence from a running system: dumps, metrics, logs, traces, database telemetry.
This lens says **what makes the evidence trustworthy**, not how to operate a given tool. Collect and pre-process
artifacts with whatever tools, MCP servers and skills the session offers for that kind of artifact; if none fits,
record a `gap` finding saying what to collect, by whom and when.

## Before concluding anything
1. **Window and baseline.** State the incident window and compare it with a comparable baseline (same weekday and
   hour, or the same window before the change). Right after a restart a system looks artificially healthy: say so.
2. **Clock alignment.** Every source has its own time zone or epoch. Normalize to one time zone before correlating
   and write which one you used.
3. **Size of the evidence.** Say how much you looked at (minutes, samples, servers, rows). A 15-minute window is not
   a stable hour; one sample is not a trend.
4. **Granularity.** Cluster-wide averages over long steps hide relations; prefer per instance and fine steps, and
   tails (p95/p99) over means when available.

## Building the picture
- **Correlated timeline**: `time — source — observation — reference (query/file)`; mark deploys, config changes and
  restarts.
- **Leading indicator**: which signal moved first? (pool waits before latency, GC pauses before latency, DB lock
  waits before pool waits…). Precedence is a clue, not proof.
- **Who causes vs who suffers**: separate the resource holder (blocker, hot thread, saturated dependency) from the
  victims queued behind it.
- **Same symptom in several places**: same dependency slow on every instance → external cause; one instance much
  worse with the same load → local cause.
- **Repeated identical counts** across different operations (same number of executions per hour) suggest a single
  trigger upstream.

## From correlation to cause
- Correlation is not causation: state the **mechanism** that links cause and effect, or label `[inference]`.
- When the decision depends on it, ask for (or run, if the tools exist) a stronger test: rank correlation, lagged
  correlation, precedence tests, partial correlation controlling a suspected mediator or common cause.
- Confirm the mechanism in a second, independent kind of evidence (a dump or the code path that explains the metric).

## Pitfalls
Averages hide tails; counters reset on restart (use rates/deltas); dashboards may filter instances; different load
between windows needs per-unit comparison (e.g. CPU per thousand requests); personal data appears in dumps, logs and
query texts — quote only what is needed, masked.
