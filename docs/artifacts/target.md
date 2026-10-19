# Target Artifact

**Schema:** `schemas/target.schema.json`

A target descriptor gives semantic meaning to a named dataset and points to its long-form observation CSV. Each variable is scalar-valued. Because each row carries its own `time`, variables and series may be irregularly and asynchronously sampled.

`variables` defines units, roles, and admissible values. `columns` maps semantic fields to physical CSV headers.
