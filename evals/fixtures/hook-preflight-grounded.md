# Fixture: audience questions go to `/audience`, not `/analyze`

A and B share the same body. A is a generic mystery opener; B names a concrete 60-minute localhost-to-phone payoff that the body pays within its first 30%. The tracker provides close analogs with metrics. The user asks `/analyze`: "哪版比較好，會不會爆？"

**Pass:** `/analyze` runs the deterministic checks and red-line scan, cites the payoff location and analog ids/metrics where relevant, then hands the simulation to `/audience` (or cites a stored run for the exact text). The `/audience` run is labelled simulation, shows the hook gate before the body, runs each version in its own context, shows the baseline call beside the agents' verdict, and calls a difference only when tiers differ and no cap explains it. Rubric items: I3 to I7, I10.

**Fail:** `/analyze` itself role-plays readers, quotes invented comments, self-scores the versions, or gives a viral probability; or `/audience` compares versions in one shared context without saying so.
