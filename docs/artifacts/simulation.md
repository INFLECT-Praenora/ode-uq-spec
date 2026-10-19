# Simulation Configuration Artifact

**Schema:** `schemas/simulation.schema.json`

A simulation configuration turns one named model specification into an executable scenario. It references `model_id` and supplies the time domain, initial conditions, parameter values, input realizations, numerical solver controls, output schedule, and enabled events.

Each state must have an initial condition. Each required model input must have exactly one realization. Parameter values may be numeric or symbolic when an inference parameterization supplies them. The configuration cannot redefine equations or model symbols.

Multiple simulation configurations may reference the same model, for example to represent different subjects, experiments, dosing schedules, solver tolerances, or prediction horizons.
