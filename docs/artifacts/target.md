# Target Artifact

**Schema:** `schemas/target.schema.json`

A target descriptor gives semantic meaning to a named dataset and points to its long-form observation CSV. Each variable is scalar-valued. Because each row carries its own `time`, variables and series may be irregularly and asynchronously sampled.

`variables` defines units, roles, and admissible values: each variable `id` is unique, and `lower_bound` and `upper_bound`, when given, are inclusive limits on the quantity the variable measures, not on recorded values (`lower_bound` must not exceed `upper_bound`). Measurement error can place a recorded value outside them; such an observation remains data. Detection and quantification limits are expressed by censoring, not bounds. `columns` maps semantic fields to physical CSV headers.
