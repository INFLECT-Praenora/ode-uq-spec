# Run Artifact

**Schema:** `schemas/run.schema.json`

A run records one computational attempt and references both the parameterization and simulation configuration. Solver configuration is not duplicated in the run. If an implementation must change a simulation setting, it records the exact change under `simulation_overrides` for reproducibility.

The run also preserves the algorithm, seeds, software version, environment, source revision, timestamps, status, and input digests. Failed runs remain valid provenance records.
