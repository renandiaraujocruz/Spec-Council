# spec-council

An agent skill to **expand and stress-test specifications**: ideas, solution architecture, systems analysis, code
investigation and production diagnosis (thread dumps, heap dumps, metrics via a Grafana MCP, database telemetry via
an MCP). You describe the problem in as much detail as you can; a **council of roles, each running on a different
model**, gathers evidence, attacks weak points, explores strengths and opportunities, debates only where it
disagrees, and an **independent judge** delivers a prioritized dossier.

The skill's instructions are in English. Everything written for you — questions, progress notes and every file of
the dossier — comes out in **the language you start the conversation in**.

## Installation

The skill lives in `~/.agents/skills/spec-council` (open Agent Skills format, read by GitHub Copilot).
First clone the repository into that folder:

| System | Command |
|---|---|
| Windows | `git clone https://github.com/renandiaraujocruz/Spec-Council "$env:USERPROFILE\.agents\skills\spec-council"` |
| Linux / macOS / WSL | `git clone https://github.com/renandiaraujocruz/Spec-Council ~/.agents/skills/spec-council` |

Then run the installer. The installers are idempotent:

| System | Command |
|---|---|
| Windows (PS 5.1 or 7) | `powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.agents\skills\spec-council\install.ps1"` |
| Linux / macOS / WSL / Git Bash | `bash ~/.agents/skills/spec-council/install.sh` |

To update, run `git pull` in the same folder and then run the installer again.

What they do:
- link the skill into `~/.claude/skills/spec-council` (junction on Windows, symlink elsewhere) for Claude Code — single source;
- generate optional `council-<role>` agents from `roles/*.md`:
  `~/.copilot/agents/council-<role>.agent.md` and `~/.claude/agents/council-<role>.md`
  (generated files carry a marker; **edit `roles/*.md` and rerun the installer**, not the generated files);
- warn about CRLF in bash/python scripts and about a missing Python.

Copilot reads personal skills from both `~/.copilot/skills` and `~/.agents/skills`; the skill lives only in the
latter, so it is listed once.

Options: `-NoAgents` / `--no-agents` (skill only), `-Uninstall` / `--uninstall` (removes links and generated agents;
never deletes the skill's content or files without the marker).

Restart Copilot / Claude Code after installing.

## Usage

Ask in natural language or call the skill by name (`/spec-council` in Claude Code; in Copilot it is loaded from its
description or by asking "use the spec-council skill"). Write the full *brain dump*: context, goal, constraints,
what you already know, what you already tried, evidence sources.

Examples:
- **Idea**: "spec-council: I want a multichannel notification service for portal X… (details)".
- **Analysis**: "spec-council, full mode: analyze the architecture of the billing module in this repository; I'm
  worried about coupling with the legacy system and the nightly batch…".
- **Diagnosis**: "spec-council: since Tuesday's deploy the query API has p99 spikes of 8 s. I have 3 thread dumps
  in `C:\dumps\td-*.txt`, a histogram in `histo-*.txt`, and Grafana and Postgres are available via MCP;
  window 2–4 pm yesterday."
- **Resume**: "spec-council resume 2026-12-03-notifications — the validation plan spikes gave these results…".

### Flow
0. **Intake** — the facilitator builds the *Problem Brief* (`00-brief.md`), classifies the mode (`idea`, `analysis`,
   `diagnosis`) and depth (`quick` by default, `full` on request or high stakes), inventories sources (repositories,
   dumps, available MCPs) and asks **only** about critical gaps.
1. **Evidence** — researcher, code investigator and runtime investigator in parallel → `01-evidence.md`
   with a correlated timeline (deploys ↔ metrics ↔ dumps ↔ code).
2. **Council, blind round** — devil's advocate, opportunity explorer, architect, business/user/operations,
   each with its own lenses (pre-mortem, STRIDE-lite, ISO 25010, SCAMPER, 5 whys/Ishikawa…).
3. **Divergence** — if there are material disputes, a cross-rebuttal with anonymized findings (at most 2 rounds).
4. **Synthesis** — the judge (a model outside the panel) consolidates, prioritizes, records dissent and open
   questions → `03-synthesis.md` and, when useful, `04-validation-plan.md`.

Mixed interaction: it runs on its own, but stops when a critical gap would change scope/conclusions, when you need
to collect an artifact, or when something could affect production.

### Where the dossier goes
- Copilot: `<session folder>/files/council/<date>-<slug>/`.
- Claude Code (no session folder): `~/.agents/council-runs/<date>-<slug>/`.
- Or wherever you ask. Contents: `00-brief.md`, `01-evidence.md`, `02-council/round-N/<role>.md`,
  `03-synthesis.md`, `04-validation-plan.md`, `run.json` (mode, language, seed, model/tier per role, rounds).

## Model rotation

`models.json` defines, per tool, the models with a **family** (vendor) and a **tier** (`light`, `standard`,
`heavy`), and the tier/effort each role requires. The draw (`scripts/pick_models.py` or `pick_models.ps1`, same
result for the same seed):
- draws **within the required tier** — heavy roles (devil's advocate, architect, runtime, judge) never get a light
  model; mechanical tasks (summarizer) never spend a heavy model; when a tier is missing it moves up to a stronger
  one and only moves down with a warning;
- maximizes family diversity in the panel; the judge gets a model not used by the panel;
- records the seed in `run.json` (reproducible; "seed S", "model X for the judge" and "no rotation" are accepted).

> **Review `models.json`**: the tier classification is an initial proposal. Adjust it as models come and go.

Manual test: `python3 scripts/pick_models.py --tool copilot --roles devils-advocate,architect,judge --available <ids> --seed 42`
(or `powershell -File scripts\pick_models.ps1 -Tool copilot -Roles ... -Available ... -Seed 42`).

## Runtime evidence
- **Thread dumps**: `scripts/thread_dump_summary.py td1.txt td2.txt td3.txt [--json]` — states, pools, contended
  monitors with owner, deadlocks, threads stuck across samples, CPU deltas. Ideal: 3 dumps ~10 s apart.
- **Heap**: `scripts/heap_dump_report.sh` / `.ps1` — on a `.hprof` it runs Eclipse MAT headless (Leak Suspects,
  Overview, Top Components; MAT 1.17 needs Java 21+); on histograms (`jcmd <pid> GC.class_histogram`) it shows the
  fastest-growing classes. Models never read the `.hprof` directly.
- **Grafana / database via MCP**: read-only, bounded windows and baseline comparison (RED/USE; slow queries,
  locks, plans via `EXPLAIN` without running DML). If an MCP is not reachable from a subagent, the facilitator
  queries it and saves the results in `RUN_DIR/evidence/`.
- Dumps and metrics may contain personal data: the dossier keeps only the necessary excerpts, masked
  (GDPR, LGPD and similar privacy laws).

## Copilot × Claude Code compatibility

| Feature | GitHub Copilot | Claude Code |
|---|---|---|
| Skill discovery | `~/.agents/skills` (native) | `~/.claude/skills` (link created by the installer) |
| Model per subagent | yes (`task` with `model`), several vendors | yes, Claude aliases only (`opus`, `sonnet`, `haiku`, `fable`) |
| Per-call effort | yes (`reasoning_effort`) | **no**; uses `effort` in the `council-<role>` frontmatter |
| Vendor diversity | full | **limited to the Claude family** (see extension below) |
| `council-<role>` agents | `~/.copilot/agents/*.agent.md` | `~/.claude/agents/*.md` |
| Questions to the user | `ask_user` | `AskUserQuestion` |
| Default dossier folder | session folder | `~/.agents/council-runs/` |
| MCPs in subagents | inherited from the session | inherited from the session |

**Optional extension (not implemented as a dependency)**: in Claude Code, for vendor diversity, you can ask for a
role to be run by an installed external CLI (for example `codex exec` or `gemini -p`) with the same prompt as §4 of
`SKILL.md`, saving the output to `02-council/round-N/<role>.md`.

The facilitator has no generated agent: it is the main session running the skill.

## Layout
```
SKILL.md              orchestration (phases, roster, draw, dispatch, run.json)
models.json           pools/tiers/families and requirement per role (editable)
roles/                _contract.md (common rules and finding format) + 10 roles
lenses/               analysis techniques (premortem, stride-lite, iso25010, scamper, thread-dump, heap-dump, …)
templates/            brief, evidence, finding, hypothesis, synthesis, validation-plan (structure in English,
                      filled in the user's language)
scripts/              pick_models.{py,ps1}, thread_dump_summary.py, heap_dump_report.{sh,ps1}
install.ps1 / .sh     install/uninstall
```

## Troubleshooting
- **`set: pipefail: invalid option` / `$'\r': command not found`**: a `.sh`/`.py` file with CRLF. `.gitattributes`
  forces LF; convert with `dos2unix` or `git add --renormalize .`.
- **Garbled characters in PowerShell 5.1**: the `.ps1` files must be UTF-8 **with BOM**.
- **No Python on Windows**: the draw uses `pick_models.ps1`; for `thread_dump_summary.py` install Python 3 or use
  `wsl python3` with paths converted by `wslpath`.
- **MAT not found**: `heap_dump_report` exits with code 3 and explains how to install it or generate a histogram.
- **Skill listed twice in Copilot**: an old link in `~/.copilot/skills/spec-council` duplicates the one in
  `~/.agents/skills`; remove the link (the installer never creates it).
- **Agents don't show up**: restart the tool; check that the `council-*` files were generated.
