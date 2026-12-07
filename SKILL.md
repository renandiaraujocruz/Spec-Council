---
name: spec-council
description: >
  Structured, multi-model "council" to expand and stress-test a problem specification: new ideas, solution
  architecture, systems analysis and root-cause investigation, with diverse perspectives, hypotheses debated on
  evidence and an independent judge. Use when the user wants to specify, refine, challenge or investigate a problem
  in depth and find blind spots — weaknesses, strengths, risks and opportunities — e.g. "specify", "analyze",
  "investigate the root cause", "council", "brainstorm", "review this idea/architecture", "weak points",
  "red team", "spec council", "/spec-council" (in any language). Also to resume a previous council run.
license: MIT
---
# Spec Council

A facilitated method in which diverse agents — **different models, different lenses** — expand the user's detailed
description, gather evidence, challenge it, debate only where they disagree, and an independent judge synthesizes
a prioritized dossier.

**Language.** Instructions, role prompts and templates are written in English. **Everything written for the user** —
progress notes, questions, the brief, every report and the final synthesis — is in the **language the user used to
start the conversation** (`LANGUAGE`, recorded in the brief and in `run.json`). Switch only if the user explicitly
asks for another language.

`SKILL_DIR` = the folder containing this file (resolve symlinks/junctions; e.g. `~/.agents/skills/spec-council`).

## 0. Ground rules for the orchestrator (you)
- You are the **facilitator** (`roles/facilitator.md`). You orchestrate; you do not write council findings.
- **Interaction: mixed.** Run autonomously, but stop and ask the user (`ask_user` in Copilot / `AskUserQuestion` in
  Claude Code; plain question otherwise) when: (a) a critical gap would change scope, mode or conclusions; (b) a
  needed artifact must be collected by the user; (c) an action could affect production (heavy queries, anything
  non-read-only). Batch questions into a single form. Never ask about things you can discover yourself.
- **Read-only** on systems, data and code. Mask personal data and secrets everywhere.
- **Model diversity is the point**: always dispatch council roles with the model drawn by the picker (§3), passing
  the model **per call**. This is an explicit requirement of this skill.
- Keep the user informed with short progress notes per phase.

## 1. Intake (phase 0)
1. Detect `LANGUAGE` from the user's first message (e.g. `pt-BR`, `en`, `es`).
2. Create the run folder (`RUN_DIR`):
   - If the harness gives you a session folder (Copilot: `<session-state>/<id>/files/`), use `<that>/council/<YYYY-MM-DD>-<slug>/`.
   - Otherwise (e.g. Claude Code): `~/.agents/council-runs/<YYYY-MM-DD>-<slug>/`.
   - If the user named a destination, use it.
3. Write `00-brief.md` from `templates/brief.md` in `LANGUAGE`, preserving the user's original text in section 10.
   Classify **MODE**: `idea` (new idea/solution), `analysis` (existing system/architecture/process), `diagnosis`
   (problem/incident/bug). Choose **DEPTH**: `quick` by default; `full` when the user asks, or when stakes/complexity
   are high (production incident with business impact, one-way-door architecture decision, regulatory exposure).
4. **Evidence source inventory** (brief §9): repositories/paths in the workspace; artifacts the user mentioned
   (thread dumps, heap dumps/histograms, logs, traces, exports); **MCP servers present in your tool list** (e.g.
   metrics, databases, logs, issue trackers, docs); **other tools and skills the session offers** that can collect
   or process evidence; time window; environment. Note what is missing.
5. Apply `lenses/assumption-mapping.md` to the brief. Ask the user only about critical gaps (one form). For missing
   runtime evidence, tell them what to collect, when and in which conditions (`lenses/runtime-evidence.md`); for the
   exact commands rely on the tools and skills available for that kind of artifact.
6. Show the user a 5-line summary of the brief (mode, depth, roster, sources) and continue — no approval wait unless
   something critical is unclear.

## 2. Roster
| MODE | quick | full (adds) |
|---|---|---|
| idea | researcher, devils-advocate, opportunity-explorer, judge | architect, business-user-ops |
| analysis | code-investigator¹, devils-advocate, opportunity-explorer, architect, judge | researcher, business-user-ops |
| diagnosis | code-investigator¹, runtime-investigator², devils-advocate, judge | researcher, architect, business-user-ops |

¹ only when there is code to inspect. ² only when there are runtime artifacts or telemetry MCPs.
Add `summarizer` when any artifact is too large to read whole (> ~150 KB of text / > ~3k lines of logs).
The user may add/remove roles explicitly.

## 3. Model draw (capability-matched rotation)
`models.json` defines tiers (`light`/`standard`/`heavy`), families and the tier+effort each role needs. The picker
draws randomly **within the required tier** (falls back to a stronger tier, never silently weaker), maximizes vendor
diversity in the panel, gives the judge a model not used by any panel member and preferably of an unused family.

1. Build `--available` from the models your harness really offers:
   - Copilot: the allowed values of the `model` parameter of your subagent (`task`) tool.
   - Claude Code: `opus,sonnet,haiku,fable` (aliases accepted by the Agent tool).
2. Pass `--main-family` with your own model's family if you know it (soft nudge away from your own biases).
3. Run the first that works (same algorithm and same result for a given seed):
   - `python3 "$SKILL_DIR/scripts/pick_models.py" --tool <copilot|claude> --roles <csv> --available <csv> [--main-family F] [--seed S]`
   - `python` / `py -3` instead of `python3`.
   - `pwsh -NoProfile -File "$SKILL_DIR/scripts/pick_models.ps1" -Tool <t> -Roles <csv> -Available <csv> [-MainFamily F] [-Seed S]`
     (or `powershell -NoProfile -ExecutionPolicy Bypass -File ...` on Windows).
   - No runtime at all: apply the algorithm by hand — for each role take the required tier, prefer the least-used
     family, then the least-used model; judge: a model not used by the panel; record `seed: "manual"`.
4. Save the JSON into `run.json` (see §8). Honor user overrides (e.g. "model X for the judge", "no rotation",
   "seed S") and record them. Reuse the same model per role across rounds of a run.
5. Report any picker `warnings` to the user in one line.

## 4. Dispatching a role
Dispatch each role as a **subagent**, in parallel when they are independent:
- **Copilot**: `task` tool, `agent_type` = `council-<role>` if that custom agent exists, else `general-purpose`;
  `model` = assignment.model; `reasoning_effort` = assignment.effort; `mode: background` for parallel members.
- **Claude Code**: Agent tool, `subagent_type` = `council-<role>` if installed (its frontmatter carries `effort`),
  else `general-purpose`; `model` = assignment.model (alias). Per-call effort is not supported there.
- Other harnesses without per-call model selection: run roles sequentially in the main session, and state in
  `run.json` that diversity was not achieved.

Prompt template (fill the brackets; keep the prompt itself in English):
```
You are the <ROLE> member of a spec council run. Model id: <MODEL> (write it in your report header).
SKILL_DIR=<abs path>  RUN_DIR=<abs path>  ROUND=<n>  MODE=<mode>  DEPTH=<depth>  LANGUAGE=<language>
1. Read SKILL_DIR/roles/_contract.md and SKILL_DIR/roles/<ROLE>.md and follow them strictly.
   Lenses and templates referenced there are under SKILL_DIR.
2. Read RUN_DIR/00-brief.md and, if present, RUN_DIR/01-evidence.md.
   <ROUND>=2+: also read RUN_DIR/02-council/round-<n>/_packet.md (anonymized findings and disputes) and answer every dispute.
3. Context: <repos/paths, artifact paths, MCP servers and other tools/skills available, time window, constraints>.
4. Write your report in LANGUAGE to RUN_DIR/02-council/round-<n>/<ROLE>.md (create folders as needed).
   If you cannot write files, return the full report as your final message instead.
5. Final message: summary of at most 10 lines. Do not try to identify other council members.
```
If a member returns the report instead of writing it, save it yourself verbatim.
If a member fails or times out, retry once with the next model the picker would choose (`--exclude` the failed id).

## 5. Phases
1. **Evidence (ROUND=0)** — in parallel: researcher, code-investigator, runtime-investigator (those in the roster).
   Then write `01-evidence.md` (`templates/evidence.md`): merged summary, **correlated timeline**, evidence gaps.
   If a gap is critical and only the user can fill it, ask now (mixed interaction), then continue.
   In `quick` depth for `idea`, the researcher runs here and does not repeat in round 1.
2. **Council round 1 (blind)** — in parallel, remaining roster members except the judge. No member sees another's output.
3. **Divergence check** — per `roles/facilitator.md`; write `02-council/round-1/divergence.md`.
   - Material disputes found and rounds < 3 → build `02-council/round-<n+1>/_packet.md` (all findings anonymized as
     `P1..Pn` in shuffled order + a numbered list of disputes) and run a **rebuttal round** with the involved members
     plus the devil's advocate. Repeat the check. Maximum 2 rebuttal rounds.
   - Otherwise → synthesis.
4. **Synthesis** — dispatch the judge with all files; it writes `03-synthesis.md` (`templates/synthesis.md`) and,
   when useful, `04-validation-plan.md`.
5. **Close** — show the user: executive summary, top priorities, unresolved dissent, open questions, and the
   `RUN_DIR` path. Offer next steps: run validations, deepen a topic (`full`), or resume later.

## 6. Runtime evidence
- The council reasons about evidence; it does not ship tools to collect or parse it. Collect and pre-process dumps,
  metrics, logs, traces and database telemetry with the tools, MCP servers and skills the session offers for that
  kind of artifact, and judge the result with `lenses/runtime-evidence.md`.
- Never load huge or binary artifacts (heap dumps, multi-GB logs) into context: use a tool that summarizes them, or
  the `summarizer` role for large text.
- Read-only, bounded windows, baseline comparison. Subagents inherit the session's MCP servers in Copilot and Claude
  Code; if one is not reachable from a subagent, query it yourself and save the results under `RUN_DIR/evidence/`.
- If no tool exists for an artifact, record the gap and tell the user what to collect or which tool would help.
- Running Python (model draw): try `python3`, `python`, `py -3`; on Windows without Python, WSL works:
  `wsl python3 "$(wsl wslpath -a '<C:\path\script.py>')" <args with paths converted by wslpath>`.
- Helper scripts print in English; translate what you show the user into `LANGUAGE`.

## 7. Resume and iterate
`spec-council resume <slug or path>`: read `run.json` and the dossier; ask what changed (new evidence, validation
results, scope change); append to `00-brief.md` (section "Updates", written in `LANGUAGE`), rerun from the earliest
affected phase with the **same seed and assignments** unless the user asks for a new draw; the judge produces
`03-synthesis.md` again (keep the old one as `03-synthesis.v<N>.md`). Keep the run's `LANGUAGE` unless the user
asks to change it.

## 8. `run.json`
```json
{
  "slug": "...", "created_at": "ISO-8601", "tool": "copilot|claude|other", "mode": "...", "depth": "...",
  "language": "pt-BR",
  "picker": { "...": "full picker JSON (seed, assignments, warnings)" },
  "overrides": ["user requested ..."],
  "rounds": [ { "n": 0, "roles": ["researcher"] }, { "n": 1, "roles": ["..."], "disputes": 3 } ],
  "notes": "facilitator's own opinions, kept out of the panel",
  "diversity_achieved": true
}
```

## 9. Cost and focus
`quick` is the default. Do not add roles "just in case". Use `summarizer` (light tier) for mechanical compression
instead of heavy models. Stop rebuttals as soon as disputes are resolved or clearly evidence-bound.
