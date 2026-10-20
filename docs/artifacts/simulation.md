# Simulation Configuration Artifact

**Schema:** `schemas/simulation.schema.json`

A simulation configuration turns one named model specification into an executable scenario. 
It references `model_id` and supplies the time domain, initial conditions, parameter values, input realizations, numerical solver controls, output schedule, and enabled events.

Each state must have an initial condition. Initial conditions and parameter values are numbers or expressions over the model source's symbols; 
they replace the source's nominal values and initial assignments, and every source symbol without a value must be set. 
Inputs drive input-eligible source parameters (non-constant parameters that no rule or event sets) with a constant, a table, or an expression; 
parameters a simulation does not drive keep their source values. `events_enabled` names source events by `id`, and all events stay enabled when it is absent. 
Initial values take effect at `time_domain.start`. The configuration cannot redefine equations or model symbols.

Multiple simulation configurations may reference the same model, for example to represent different subjects, experiments, dosing schedules, solver tolerances, or prediction horizons.
