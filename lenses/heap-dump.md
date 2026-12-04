# Lens: Heap dumps (JVM)

Heap dumps are binary and huge: **never** read the `.hprof` into context. Analyze reports produced from it.

## Collecting (tell the user exactly this when missing)
- On demand: `jcmd <pid> GC.heap_dump /tmp/heap.hprof` (pauses the JVM; size ≈ used heap; contains **sensitive data**).
- Automatically: `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/dumps`.
- Cheap alternative (no full dump): `jcmd <pid> GC.class_histogram > histo.txt` — take 2–3 over time to see growth.
- Native memory: `-XX:NativeMemoryTracking=summary` + `jcmd <pid> VM.native_memory summary`.

## Pre-processing
`scripts/heap_dump_report.sh <heap.hprof>` (Linux/macOS/Git Bash) or `scripts/heap_dump_report.ps1 <heap.hprof>`
runs Eclipse MAT headless (Leak Suspects, Top Components, System Overview) if `MAT_HOME` or `ParseHeapDump` is found,
and unzips the HTML reports to text. Without MAT it explains how to get it and falls back to class histograms.

## What to look for
- Leak suspects: one object/class retaining a big share of the heap; follow the path to GC roots
  (static collections, caches without eviction, ThreadLocals, listeners not removed, session stores).
- Histogram growth between snapshots: classes whose instance count only grows.
- Big `byte[]`/`char[]`/`String`: buffering whole payloads, logging huge objects, unbounded result sets (ORM fetching all rows).
- Many duplicated strings / boxed primitives → memory efficiency opportunities.
- Heap fine but RSS high → native memory (direct buffers, threads, metaspace, JNI): check NMT and container limits.
- Correlate with GC metrics: frequency of full GCs, old-gen after-GC floor rising over time = leak.
