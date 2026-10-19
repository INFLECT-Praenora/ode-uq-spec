# Parameterization Artifact

**Schema:** `schemas/parameterization.schema.json`

A parameterization binds a named model, a compatible simulation configuration, and named target data. It defines inferential substitutions into the simulation, observation mappings, likelihoods, priors, constraints, objectives, and requested uncertainty products.

The referenced simulation provides baseline initial conditions, parameter values, input realizations, solver controls, and output-time policy. Estimated model parameters or initial conditions override baseline values only for each evaluation and do not mutate the simulation artifact.
