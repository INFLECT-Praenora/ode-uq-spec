# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Overview

ODE-UQ is a specification, not an implementation: portable artifacts for parameterizing named ODE models against multivariate, irregularly sampled target data with explicit uncertainty quantification. It covers interchange and provenance only and deliberately does not prescribe a solver, optimizer, sampler, programming language, or storage backend, so keep implementation-specific requirements out of it.

**Status:** early prototype (spec and schema versions are `0.0.0`). Some aspects of the specification will be replaced with community standards and formats (e.g., SBML, Antimony); which parts is not yet recorded in the repo. The bespoke model artifact (`schemas/model.schema.json`) and expression language (spec §5.1) overlap most directly with those formats, so confirm scope with the maintainers before building tooling around them or extending them.

## Commands

The only tooling is the reference validator (`tools/validate.py`: stdlib + `jsonschema`, JSON Schema Draft 2020-12):

```bash
pip install jsonschema
python tools/validate.py examples/project.json   # manifest path; this is also the default
```

Failures print `ERROR <file>:/<json-pointer>: <message>` (`<file>:<line>` for CSV rows, bare `<file>` for whole-file problems) and exit 1. It only takes a project manifest, so an artifact is checked only if a manifest references it. There is no test suite, lint config, or package metadata; the example project passing the validator is the only automated check.

## Architecture

### Sources of truth

- `docs/specification.md` is normative (its MUST/SHOULD/MAY keywords, §1); `docs/conventions.md` covers encoding, units, time, missing/censored values, and security.
- `schemas/*.schema.json` (one per artifact type) enforce single-document structure; cross-document rules are enforced only by `tools/validate.py`.
- `docs/artifacts/*.md` are informative per-artifact notes; `examples/` is a complete project that must keep validating.

Changing an artifact's shape usually touches its schema, spec section, artifact doc, and example together.

### Artifact graph

`project.json` is the entry point: it lists every artifact by `id` plus `href` (relative hrefs resolve from the containing document), and each document's `id` must match its manifest entry. Everything else links by ID:

- `simulation.model_id` → model
- `parameterization.{model_id, simulation_id, target_id}`; `mappings[].variable_id` → target variable and `mappings[].model_quantity` → model output; `parameters[].source` → the model parameter being estimated (the example uses `observation_error` for noise parameters absent from the model)
- `run.{parameterization_id, simulation_id}`; `result.{run_id, parameterization_id}`
- `target.data.href` → long-form observation CSV (one scalar observation per row); `target.columns` maps semantic column names to physical headers, so read CSVs through that mapping rather than hardcoding headers
- Result summaries and draw CSVs refer to parameterization parameter IDs (e.g. `k12_fit`), not model parameter IDs (`k12`)

### Model/simulation separation (§2)

This is the spec's central rule. A model holds only mathematical structure (symbols, `odes`, outputs, events, invariants); its inputs are declarations only. Initial conditions, parameter values, input realizations, time domain, solver settings, and output schedule belong to a simulation, which references exactly one `model_id` and must not redefine model symbols. A parameterization's estimates override simulation values per evaluation without mutating the simulation, and a run records any change as `simulation_overrides` provenance. New fields must respect these boundaries.

### Schema conventions and gotchas

- Objects use `additionalProperties: false`: add a field to the schema before using it in an example.
- `x-` extension fields (§12) validate only where a schema declares `patternProperties: {"^x-": {}}`: each artifact's top level, href reference objects, and model states/parameters/inputs. Elsewhere (e.g. model outputs, simulation `solver`) they are rejected.
- There are no shared `$defs`/`$ref`s: the ID pattern `^[A-Za-z][A-Za-z0-9_.-]*$`, the href reference object (`id`, `href`, `media_type`, `sha256`, `role`), and the parameterization's parameter-spec object (used for both `parameters` and `initial_conditions`) are copied inline, so change every copy.
- The manifest has `spec_version` and every other artifact `schema_version`, all `const: "0.0.0"`; `$id`s use the placeholder base `https://example.org/ode-uq/0.0/`. A version bump touches every schema and example.
- Expression strings are data, not code (§5.1, conventions "Security"): tooling must parse them with the allow-listed grammar and never `eval` them (note `sympy.sympify` uses `eval`).

### Validator coverage is partial

Beyond schema validation, `tools/validate.py` checks:

- **References:** unique manifest IDs per artifact type, manifest/document ID agreement, an existing file behind every local href, declared `sha256` digests, and that the `*_id` references of simulations, parameterizations, runs, and results exist. A parameterization's simulation must share its `model_id` (§8), a run's simulation must be its parameterization's, and a result's parameterization must be its run's.
- **Model agreement:** `odes` keys and simulation `initial_conditions` keys equal the state IDs; simulation `inputs` realize exactly the model's inputs; `parameter_values`, `output.quantities`, and `events_enabled` name model parameters, outputs or states, and events.
- **Mappings and substitutions:** `variable_id` is a target variable and `model_quantity` a model output (skipped when the mapping has an `expression`); `parameters[].source` is a model parameter or `observation_error`; `initial_conditions[].source` is a state.
- **Units, as labels:** a mapped variable's unit equals the output's unless the mapping has `unit_conversion` or `expression`; observation CSV `unit` cells match their variable; simulation and target time units (target `time_unit`, else the project default) equal the model's.
- **CSVs:** the target CSV has the required columns, known `variable_id`s, and numeric times. Result artifacts with role `parameter_draws`, `predictive_draws`, or `diagnostics` and a `text/csv` (or absent) `media_type` must have their §11 columns, the result's `run_id`, known IDs, `natural`/`transformed` scales, and finite decimal numbers (integer-valued `chain`/`draw`). Summaries and result CSVs may name parameterization parameters, initial conditions, or derived quantities; prediction `variable_id`s may be target variables or model states or outputs.

Cross-document checks skip documents that fail schema validation, so fixing schema errors can reveal more. 
Not checked: expressions (§5.1; on hold until the maintainers decide what SBML/Antimony replaces), 
including likelihood parameter strings; dimensional compatibility of units; 
remote (URI-scheme) hrefs, absent digests, `run.input_digests`, and path sandboxing; 
non-CSV result files; `index_column`, `scope_id`, `series_id`, and prediction `unit` values; 
observation values and censoring; 
time-domain bounds; 
and ID uniqueness within a document. 
Passing it does not imply conformance.

### Examples

`examples/` is a pharmacokinetic demo: two candidate models (two-compartment and one-compartment), one target, and a simulation, parameterization, run, and result for the two-compartment model. The observations are intentionally asynchronous and nonuniform and include a missing row and a left-censored row; keep that coverage when editing.
