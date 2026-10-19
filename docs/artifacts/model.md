# Model Specification Artifact

**Schema:** `schemas/model.schema.json`

The model artifact contains only the mathematical definition of a named ODE system: symbols, state derivatives, model outputs, mathematical events, and invariants. Inputs are declarations, not data sources.

It deliberately excludes initial values, parameter values for a particular experiment, integration interval, input realization, solver method, tolerances, and output grid. Those belong to a simulation configuration. This separation allows one mathematical model to be reused across experiments, parameterizations, and numerical strategies.
