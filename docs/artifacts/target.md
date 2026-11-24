# Target Artifact

**Schema:** `schemas/target.schema.json`

A target descriptor gives semantic meaning to a named dataset and points to its long-form observation CSV. Each variable is scalar-valued. Because each row carries its own `time`, variables and series may be irregularly and asynchronously sampled.

`variables` defines units, roles, and admissible values: each variable `id` is unique, and `lower_bound` and `upper_bound`, when given, are inclusive limits on the variable's observed values (`lower_bound` must not exceed `upper_bound`). A value outside the bounds is not an error: tools warn about it. `columns` maps semantic fields to physical CSV headers.
