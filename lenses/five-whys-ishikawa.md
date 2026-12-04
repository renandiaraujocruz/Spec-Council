# Lens: 5 Whys + Ishikawa (diagnosis)

## Ishikawa (fishbone) — enumerate candidate causes per category
- **Code** (recent changes, bugs, concurrency, resource leaks)
- **Configuration** (pools, timeouts, limits, flags, JVM options)
- **Data** (volume growth, skew, bad records, missing indexes/statistics)
- **Infrastructure** (CPU/memory/disk/network, containers, nodes, DNS, certificates)
- **Dependencies** (DB, caches, queues, third-party APIs, library versions)
- **Load / usage** (peaks, new clients, batch jobs, retries, bots)
- **Process / people** (deploy procedure, manual changes, missing runbooks)

## 5 Whys — for the top candidates
Ask "why?" iteratively until you reach a cause that is actionable and **systemic**. Each step must be backed by
evidence; if a step is a guess, it becomes a hypothesis to test.

## Hypothesis format (use `templates/hypothesis.md`)
`H<n>`: statement · mechanism · evidence for · evidence against · discriminating test · status (aberta/confirmada/descartada).
Prefer tests that split hypotheses (one datum that confirms H1 and refutes H2).
