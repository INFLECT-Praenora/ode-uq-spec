# ODE-UQ Package Specification

_Portable parameterization of one or more named ordinary differential equation (ODE) models against named, 
multivariate, scalar-valued, irregularly sampled target data, with explicit uncertainty quantification (UQ)._

> This specification describes interchange and provenance. 
> It does not prescribe a particular ODE solver, optimizer, sampler, programming language, or file storage backend.

---

## Package Overview

ODE-UQ separates a study into independently identifiable artifacts:

1. **Project manifest**: names models, targets, parameterizations, runs, and outputs.
2. **Model specifications**: an SBML or Antimony source holding the biological information, equations, events, and invariants, 
plus the interface other artifacts name (time unit, states, parameters with bounds, and outputs).
3. **Simulation configurations**: initial conditions, parameter values, input realizations, time domains, solver settings, and output schedules.
4. **Target datasets**: long-form observations (_i.e._, every row is one scalar measurement) such that different observed variables can be sampled at different times.
5. **Parameterization plans**: mappings from model outputs to observed variables, parameter domains, priors, constraints, likelihoods, and derived quantities.
6. **Inference run records**: reproducibility metadata and algorithm settings.
7. **UQ result bundles**: posterior or sampling draws, point summaries, diagnostics, predictions, and provenance.

The normative specification is [`docs/specification.md`](docs/specification.md). 
JSON Schema files in [`schemas/`](schemas/) provide machine validation. 
Artifacts have their own documentation under [`docs/artifacts/`](docs/artifacts/).

## Quick start

Install the validator's dependencies (jsonschema, python-libsbml, and antimony) with [uv](https://docs.astral.sh/uv/), then validate the included example project :

```bash
uv sync
uv run python tools/validate.py examples/project.json
```

The example uses two named ODE models, one written in SBML and one in Antimony, and one named target dataset. 
Its observations are intentionally asynchronous and nonuniform.
