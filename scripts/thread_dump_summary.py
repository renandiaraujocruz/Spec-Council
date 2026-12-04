#!/usr/bin/env python3
"""Summarize one or more JVM thread dumps (jstack / jcmd Thread.print / kill -3 output).

Reports per dump: thread states, pools (by name prefix) and their states, top stack signatures,
contended monitors with owner, deadlocks; across dumps: thread-count growth, threads stuck in the same
non-idle state/frames, and top CPU consumers (cpu=...ms delta, JDK 11+). Stdlib only.

Usage: thread_dump_summary.py [--frames N] [--top N] [--json] dump1.txt [dump2.txt ...]
A single file may contain several dumps (e.g. a log with multiple kill -3 outputs).
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict

HEADER_RE = re.compile(r'^"(?P<name>.*)"\s(?P<rest>.*)$')
STATE_RE = re.compile(r'^\s+java\.lang\.Thread\.State:\s+(?P<state>\w+)')
FRAME_RE = re.compile(r'^\s+at\s+(?P<frame>.+?)\s*$')
WAIT_LOCK_RE = re.compile(r'^\s+- waiting to lock <(?P<addr>0x[0-9a-f]+)>(?: \(a (?P<cls>[^)]+)\))?')
LOCKED_RE = re.compile(r'^\s+- locked <(?P<addr>0x[0-9a-f]+)>(?: \(a (?P<cls>[^)]+)\))?')
PARK_RE = re.compile(r'^\s+- parking to wait for\s+<(?P<addr>0x[0-9a-f]+)>(?: \(a (?P<cls>[^)]+)\))?')
WAITING_ON_RE = re.compile(r'^\s+- waiting on <(?P<addr>0x[0-9a-f]+)>')
CPU_RE = re.compile(r'\bcpu=(?P<cpu>[\d.]+)ms')
NID_RE = re.compile(r'\bnid=(?P<nid>0x[0-9a-f]+|\d+)')
DUMP_START_RE = re.compile(r'^Full thread dump', re.M)
DEADLOCK_RE = re.compile(r'^Found (?:one|\d+) Java-level deadlocks?:?.*?(?=^Found \d+ deadlocks?\.|\Z)', re.M | re.S)

# Frames that mean "idle, waiting for work" — not interesting on their own. Thread.sleep/Object.wait are
# deliberately absent: a thread sleeping while holding a lock is often the culprit.
IDLE_MARKERS = (
    "ThreadPoolExecutor.getTask", "LinkedBlockingQueue.take", "LinkedBlockingQueue.poll",
    "SynchronousQueue", "ArrayBlockingQueue.take", "DelayedWorkQueue.take", "LinkedTransferQueue",
    "ForkJoinPool.awaitWork", "EPoll.wait", "EPollArrayWrapper.epollWait",
    "WindowsSelectorImpl", "KQueue.poll", "SelectorImpl.select", "ServerSocketChannelImpl.accept",
    "Socket.accept", "ReferenceQueue.remove", "Reference.waitForReferencePendingList",
    "TaskQueue.take", "CleanerImpl.run",
)


def pool_of(name):
    prev = None
    while prev != name:
        prev = name
        name = re.sub(r'[-_#.\s]*\d+$', '', name)
    return name or "(sem nome)"


def parse_dump(text):
    threads, cur = [], None
    for line in text.splitlines():
        h = HEADER_RE.match(line)
        if h and ("tid=" in line or "nid=" in line or " prio=" in line):
            cur = {"name": h.group("name"), "state": "UNKNOWN", "frames": [], "waiting_lock": None,
                   "locked": [], "released": set(), "parked_on": None, "cpu_ms": None, "nid": None}
            c = CPU_RE.search(line)
            if c:
                cur["cpu_ms"] = float(c.group("cpu"))
            n = NID_RE.search(line)
            if n:
                cur["nid"] = n.group("nid")
            threads.append(cur)
            continue
        if cur is None:
            continue
        if not line.strip():
            cur = None
            continue
        m = STATE_RE.match(line)
        if m:
            cur["state"] = m.group("state")
            continue
        m = FRAME_RE.match(line)
        if m:
            cur["frames"].append(m.group("frame"))
            continue
        m = WAIT_LOCK_RE.match(line)
        if m:
            cur["waiting_lock"] = (m.group("addr"), m.group("cls"))
            continue
        m = LOCKED_RE.match(line)
        if m:
            cur["locked"].append((m.group("addr"), m.group("cls")))
            continue
        m = PARK_RE.match(line)
        if m:
            cur["parked_on"] = (m.group("addr"), m.group("cls"))
            continue
        m = WAITING_ON_RE.match(line)
        if m:
            cur["released"].add(m.group("addr"))
    for t in threads:
        # Object.wait() releases the monitor, but jstack still prints "- locked" for the enclosing synchronized frame.
        t["locked"] = [(a, c) for a, c in t["locked"] if a not in t["released"]]
        del t["released"]
    deadlocks = [d.strip()[:3000] for d in DEADLOCK_RE.findall(text)]
    return threads, deadlocks


def split_dumps(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    starts = [m.start() for m in DUMP_START_RE.finditer(text)]
    if len(starts) <= 1:
        return [(path, text)]
    starts.append(len(text))
    return [(f"{path}#{i + 1}", text[starts[i]:starts[i + 1]]) for i in range(len(starts) - 1)]


def is_internal(t):
    """JVM-internal threads (GC, compiler, VM thread...) have no Java frames."""
    return not t["frames"]


def is_idle(t):
    if t["locked"] or t["waiting_lock"]:
        return False
    head = " ".join(t["frames"][:8])
    return any(m in head for m in IDLE_MARKERS)


def is_noise(t):
    return is_internal(t) or is_idle(t)


def summarize(label, threads, deadlocks, frames, top):
    states = Counter(t["state"] for t in threads)
    pools = defaultdict(Counter)
    for t in threads:
        if not is_internal(t):
            pools[pool_of(t["name"])][t["state"]] += 1
    sigs = defaultdict(list)
    for t in threads:
        if is_noise(t):
            continue
        sig = (t["state"], tuple(t["frames"][:frames]))
        sigs[sig].append(t["name"])
    owners = {}
    for t in threads:
        for addr, cls in t["locked"]:
            owners[addr] = (t["name"], cls, t["state"], t["frames"][:3])
    waiters = defaultdict(list)
    for t in threads:
        if t["waiting_lock"]:
            waiters[t["waiting_lock"][0]].append(t["name"])
    parked = Counter(t["parked_on"][1] or t["parked_on"][0] for t in threads if t["parked_on"] and not is_noise(t))
    return {
        "dump": label,
        "threads": len(threads),
        "idle": sum(1 for t in threads if not is_internal(t) and is_idle(t)),
        "jvm_internal": sum(1 for t in threads if is_internal(t)),
        "states": dict(states.most_common()),
        "pools": sorted(({"pool": p, "total": sum(c.values()), "states": dict(c)} for p, c in pools.items()),
                        key=lambda x: -x["total"])[:top],
        "top_signatures": [
            {"count": len(names), "state": s, "frames": list(f), "examples": names[:5]}
            for (s, f), names in sorted(sigs.items(), key=lambda kv: -len(kv[1]))[:top]
        ],
        "contended_monitors": [
            {"monitor": addr, "waiters": len(names), "examples": names[:5],
             "owner": owners.get(addr, ("(dono não encontrado)", None, None, []))[0],
             "class": owners.get(addr, (None, None, None, []))[1],
             "owner_state": owners.get(addr, (None, None, None, []))[2],
             "owner_frames": owners.get(addr, (None, None, None, []))[3]}
            for addr, names in sorted(waiters.items(), key=lambda kv: -len(kv[1]))[:top]
        ],
        "parked_on": dict(parked.most_common(top)),
        "deadlocks": deadlocks,
    }


def cross_dump(parsed, top):
    if len(parsed) < 2:
        return {}
    by_name = [{t["name"]: t for t in threads} for _, threads, _ in parsed]
    stuck = []
    for name, t0 in by_name[0].items():
        seq = [d.get(name) for d in by_name]
        if any(t is None for t in seq) or is_noise(t0):
            continue
        key0 = (t0["state"], tuple(t0["frames"][:3]))
        if all((t["state"], tuple(t["frames"][:3])) == key0 for t in seq):
            stuck.append({"thread": name, "state": t0["state"], "frames": t0["frames"][:3], "dumps": len(seq)})
    cpu = []
    first, last = by_name[0], by_name[-1]
    for name, t in last.items():
        if name in first and t["cpu_ms"] is not None and first[name]["cpu_ms"] is not None:
            delta = t["cpu_ms"] - first[name]["cpu_ms"]
            if delta > 0:
                cpu.append({"thread": name, "cpu_delta_ms": round(delta, 1), "state": t["state"], "frames": t["frames"][:3]})
    cpu.sort(key=lambda x: -x["cpu_delta_ms"])
    return {
        "thread_counts": [len(threads) for _, threads, _ in parsed],
        "stuck_non_idle": sorted(stuck, key=lambda x: (x["state"], x["thread"]))[: top * 3],
        "stuck_total": len(stuck),
        "top_cpu_delta": cpu[:top],
    }


def to_markdown(per_dump, cross):
    out = ["# Resumo de thread dumps", ""]
    previous_deadlocks = None
    for d in per_dump:
        out += [f"## {d['dump']}",
                f"- Threads: **{d['threads']}** (ociosas aguardando trabalho: {d['idle']}; internas da JVM: {d['jvm_internal']})",
                "- Estados: " + ", ".join(f"{k}={v}" for k, v in d["states"].items())]
        if d["deadlocks"] and d["deadlocks"] == previous_deadlocks:
            out += ["", "### ⚠️ DEADLOCK: o mesmo do dump anterior (persiste)"]
        elif d["deadlocks"]:
            out += ["", "### ⚠️ DEADLOCK detectado", "```", *[x for dl in d["deadlocks"] for x in dl.splitlines()], "```"]
        previous_deadlocks = d["deadlocks"]
        out += ["", "### Pools (prefixo do nome)", "| Pool | Total | Estados |", "|---|---|---|"]
        out += [f"| `{p['pool']}` | {p['total']} | " + ", ".join(f"{k}={v}" for k, v in p["states"].items()) + " |" for p in d["pools"]]
        if d["contended_monitors"]:
            out += ["", "### Monitores disputados", "| Monitor | Classe | Esperando | Dono (estado) | Frames do dono |", "|---|---|---|---|---|"]
            for m in d["contended_monitors"]:
                out.append(f"| {m['monitor']} | {m['class'] or ''} | {m['waiters']} | `{m['owner']}` ({m['owner_state'] or '?'}) | "
                           + "<br>".join(f"`{f}`" for f in m["owner_frames"]) + " |")
        if d["parked_on"]:
            out += ["", "### Estacionadas (park) em sincronizadores, exceto ociosas"]
            out += [f"- {k}: {v}" for k, v in d["parked_on"].items()]
        out += ["", "### Assinaturas de stack mais frequentes (exceto ociosas)"]
        for s in d["top_signatures"]:
            out.append(f"- **{s['count']}× {s['state']}** — ex.: " + ", ".join(f"`{n}`" for n in s["examples"]))
            out += [f"    - `{f}`" for f in s["frames"]]
        out.append("")
    if cross:
        out += ["## Entre dumps",
                "- Quantidade de threads por dump: " + " → ".join(map(str, cross["thread_counts"])), ""]
        out += [f"### Threads presas (mesmo estado e frames em todos os dumps, exceto ociosas e internas): {cross['stuck_total']}"]
        out += [f"- `{s['thread']}` {s['state']}: " + " ← ".join(f"`{f}`" for f in s["frames"]) for s in cross["stuck_non_idle"]]
        if cross["top_cpu_delta"]:
            out += ["", "### Maior consumo de CPU entre o primeiro e o último dump", "| Thread | Δ CPU (ms) | Estado | Frames |", "|---|---|---|---|"]
            out += [f"| `{c['thread']}` | {c['cpu_delta_ms']} | {c['state']} | " + "<br>".join(f"`{f}`" for f in c["frames"]) + " |"
                    for c in cross["top_cpu_delta"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+")
    p.add_argument("--frames", type=int, default=5, help="frames per stack signature (default 5)")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    parsed = []
    for path in a.files:
        for label, text in split_dumps(path):
            threads, deadlocks = parse_dump(text)
            parsed.append((label, threads, deadlocks))
    if not any(threads for _, threads, _ in parsed):
        sys.exit("nenhuma thread reconhecida: o arquivo é um thread dump HotSpot (jstack/jcmd Thread.print)?")
    per_dump = [summarize(label, threads, dl, a.frames, a.top) for label, threads, dl in parsed]
    cross = cross_dump(parsed, a.top)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.json:
        json.dump({"dumps": per_dump, "across": cross}, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(to_markdown(per_dump, cross))


if __name__ == "__main__":
    main()
