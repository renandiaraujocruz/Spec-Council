# Lens: Assumption mapping

1. Extract every assumption — explicit ("users will...") and implicit (volumes, latency, team availability,
   data quality, vendor behavior, legal interpretation, "the bug is in X").
2. Place each on two axes: **importance** (if false, does the plan/diagnosis collapse?) × **evidence** (known vs guessed).
3. Quadrant "important + guessed" = leap-of-faith assumptions → each gets a validation: experiment, data query,
   spike, stakeholder confirmation, or reading the code/metrics.
4. Record as findings of type `assumption` with the proposed validation.
