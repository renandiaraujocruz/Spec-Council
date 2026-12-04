#!/usr/bin/env python3
"""Draw a capability-matched, family-diverse model for each council role.

Deterministic for a given seed: ties are broken by sha256(seed|role|model), so the
PowerShell port (pick_models.ps1) yields the same assignment. Stdlib only.

Example:
  python3 pick_models.py --tool copilot --roles researcher,devils-advocate,architect,judge \
      --available "claude-opus-5.5,gpt-6.2-sol,..." --main-family anthropic
"""
import argparse
import datetime
import hashlib
import json
import os
import secrets
import sys

TIERS = ["light", "standard", "heavy"]


def tie(seed, role, model_id):
    return hashlib.sha256(f"{seed}|{role}|{model_id}".encode("utf-8")).hexdigest()


def tier_fallbacks(tier):
    """Required tier first, then stronger tiers, then weaker ones (never silently weaker)."""
    i = TIERS.index(tier)
    return [tier] + TIERS[i + 1:] + list(reversed(TIERS[:i]))


def split_csv(value):
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def pick(config, tool, roles, seed, available=None, exclude=(), main_family=None):
    models = config["tools"][tool]["models"]
    if available:
        allowed = set(available)
        models = [m for m in models if m["id"] in allowed]
    models = [m for m in models if m["id"] not in set(exclude)]

    family_count = {}
    model_count = {}
    if main_family:
        family_count[main_family] = 1  # soft nudge away from the orchestrator's own family
    assignments = {}
    warnings = []

    role_specs = config["roles"]
    unknown = [r for r in roles if r not in role_specs]
    if unknown:
        raise SystemExit(f"unknown roles: {', '.join(unknown)}")
    panel = [r for r in roles if role_specs[r].get("panel")]
    others = [r for r in roles if not role_specs[r].get("panel")]

    for role in panel + others:
        spec = role_specs[role]
        chosen_tier, candidates = None, []
        for t in tier_fallbacks(spec["tier"]):
            candidates = [m for m in models if m["tier"] == t]
            if candidates:
                chosen_tier = t
                break
        if not candidates:
            raise SystemExit(f"no model available for role '{role}'")
        if chosen_tier != spec["tier"]:
            warnings.append(f"{role}: no '{spec['tier']}' model available, using '{chosen_tier}'")

        if role == "summarizer":
            key = lambda m: (model_count.get(m["id"], 0), tie(seed, role, m["id"]))
        elif role == "judge":
            # Never let a model grade its own output if any alternative exists; then prefer an unseen family.
            key = lambda m: (
                model_count.get(m["id"], 0),
                family_count.get(m["family"], 0),
                tie(seed, role, m["id"]),
            )
        else:
            key = lambda m: (
                family_count.get(m["family"], 0),
                model_count.get(m["id"], 0),
                tie(seed, role, m["id"]),
            )
        best = min(candidates, key=key)
        if spec.get("panel") or role == "judge":
            family_count[best["family"]] = family_count.get(best["family"], 0) + 1
        model_count[best["id"]] = model_count.get(best["id"], 0) + 1
        assignments[role] = {
            "model": best["id"],
            "family": best["family"],
            "tier": chosen_tier,
            "required_tier": spec["tier"],
            "effort": spec["effort"],
        }

    if "judge" in assignments:
        judge_family = assignments["judge"]["family"]
        shared = [r for r in panel if assignments[r]["family"] == judge_family]
        if shared:
            warnings.append(f"judge shares family '{judge_family}' with: {', '.join(shared)}")

    return {
        "tool": tool,
        "seed": seed,
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "assignments": assignments,
        "families_in_panel": sorted({assignments[r]["family"] for r in panel}),
        "warnings": warnings,
    }


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tool", choices=["copilot", "claude"], required=True)
    p.add_argument("--roles", required=True, help="comma-separated role ids (see models.json)")
    p.add_argument("--seed", help="reuse to reproduce a draw; random when omitted")
    p.add_argument("--available", help="comma-separated model ids the harness actually offers")
    p.add_argument("--exclude", help="comma-separated model ids to skip")
    p.add_argument("--main-family", help="family of the orchestrating session (soft-avoided)")
    p.add_argument("--config", default=os.path.join(here, "..", "models.json"))
    a = p.parse_args(argv)

    with open(a.config, encoding="utf-8") as f:
        config = json.load(f)
    seed = a.seed or secrets.token_hex(4)
    result = pick(config, a.tool, split_csv(a.roles), seed,
                  split_csv(a.available) or None, split_csv(a.exclude), a.main_family)
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
