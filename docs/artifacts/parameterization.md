# Parameterization Artifact

**Schema:** `schemas/parameterization.schema.json`

A parameterization binds a named model, a compatible simulation configuration, and named target data. 
It defines inferential substitutions into the simulation, observation mappings, likelihoods, priors, constraints, objectives, and requested uncertainty products.

The referenced simulation provides baseline initial conditions, parameter values, input realizations, solver controls, and output-time policy; 
symbols it does not set keep the model source's nominal values. 
Estimated model parameters or initial conditions override baseline values only for each evaluation and do not mutate the simulation artifact. 
Expressions use SBML Level 3 infix syntax (specification §5.1), so the parameter, initial-condition, and derived-quantity IDs they name match `^[A-Za-z][A-Za-z0-9_]*$`.
