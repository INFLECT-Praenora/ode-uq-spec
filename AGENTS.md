# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Overview

ODE-UQ is a specification, not an implementation: portable artifacts for parameterizing named ODE models against multivariate, irregularly sampled target data with explicit uncertainty quantification. It covers interchange and provenance only and deliberately does not prescribe a solver, optimizer, sampler, programming language, or storage backend, so keep implementation-specific requirements out of it.

**Status:** early prototype (spec and schema versions are `0.0.0`). Some aspects of the specification will be replaced with community standards and formats. So far, models defer their mathematics to an SBML or Antimony source (spec §5), and expressions use SBML Level 3 infix syntax (spec §5.1). Which other parts will change is not yet recorded in the repo, so confirm scope with the maintainers before building tooling around the remaining bespoke artifacts or extending them.

## Commands

The only tooling is the reference validator (`tools/validate.py`): `jsonschema` checks JSON Schema Draft 2020-12, and `python-libsbml` and `antimony` check model sources and expressions. `pyproject.toml` and `uv.lock` pin them; the repo is not an installable package (`[tool.uv] package = false`). `.python-version` selects Python 3.13 because the antimony 3.2.0 wheel's metadata declares cp313 (its filename says `py3-none`, and it works on any Python 3), so uv reinstalls it on every run under other versions. antimony publishes no sdist and wheels only for macOS arm64 (14+), macOS x86_64 (15+), Linux x86_64 (manylinux_2_28), and Windows x64.

```bash
uv sync
uv run python tools/validate.py examples/project.json   # manifest path; this is also the default
```

Warnings print `WARNING <file>:<line>: <message>` and do not fail the run. Failures print `ERROR <file>:/<json-pointer>: <message>` (`<file>:<line>` for CSV rows and SBML source errors, bare `<file>` for whole-file problems) and exit 1. It only takes a project manifest, so an artifact is checked only if a manifest references it. There is no lint config; the example project passing the validator is the main automated check, and `tests/` holds unittest tests of the target checks and the target CSV dialect (`uv run python -m unittest discover tests`).

## Architecture

### Sources of truth

- `docs/specification.md` is normative (its MUST/SHOULD/MAY keywords, §1); `docs/conventions.md` covers encoding, units, time, missing/censored values, and security.
- `schemas/*.schema.json` (one per artifact type) enforce single-document structure; cross-document rules are enforced only by `tools/validate.py`.
- `docs/artifacts/*.md` are informative per-artifact notes; `examples/` is a complete project that must keep validating.

Changing an artifact's shape usually touches its schema, spec section, artifact doc, and example together.

### Artifact graph

`project.json` is the entry point: it lists every artifact by `id` plus `href` (relative hrefs resolve from the containing document), and each document's `id` must match its manifest entry. Everything else links by ID:

- `simulation.model_id` → model; `model.source.href` → the model's SBML or Antimony file. A simulation's `inputs[].input_id` and `events_enabled` name a non-constant source parameter and source event `id`s, which only the source declares
- `parameterization.{model_id, simulation_id, target_id}`; `mappings[].variable_id` → target variable and `mappings[].model_quantity` → model output; `parameters[].source` → the model parameter being estimated (the example uses `observation_error` for noise parameters absent from the model)
- `run.{parameterization_id, simulation_id}`; `result.{run_id, parameterization_id}`
- `target.data.href` → long-form observation CSV (one scalar observation per row); `target.columns` maps semantic column names to physical headers, so read CSVs through that mapping rather than hardcoding headers
- Result summaries and draw CSVs refer to parameterization parameter IDs (e.g. `k12_fit`), not model parameter IDs (`k12`)

### Model/simulation separation (§2)

This is the spec's central rule. A model's JSON is an interface (time unit, states, parameters, outputs) over an SBML or Antimony source that holds the mathematical structure: reactions or rate rules, assignment-rule outputs, events, and constraints as invariants. Numeric values in the source are only nominal defaults. Initial conditions, parameter values, input realizations, time domain, solver settings, and output schedule belong to a simulation, which references exactly one `model_id` and must not redefine model symbols. A simulation means the source with its values replaced (§6): entries become initial assignments, time-varying inputs become assignment rules, and initial values take effect at `time_domain.start`. A parameterization's estimates override simulation values per evaluation without mutating the simulation, and a run records any change as `simulation_overrides` provenance. New fields must respect these boundaries.

### Schema conventions and gotchas

- Objects use `additionalProperties: false`: add a field to the schema before using it in an example.
- `x-` extension fields (§12) validate only where a schema declares `patternProperties: {"^x-": {}}`: each artifact's top level, href reference objects (including the model's `source`), and model states, parameters, and outputs. Elsewhere (e.g. simulation `solver`) they are rejected.
- There are no shared `$defs`/`$ref`s: the ID pattern `^[A-Za-z][A-Za-z0-9_.-]*$`, the href reference object (`id`, `href`, `media_type`, `sha256`, `role`; the model's `source` copy adds a required `format`), and the parameterization's parameter-spec object (used for both `parameters` and `initial_conditions`) are copied inline, so change every copy. IDs that expressions can name (model states, parameters, and outputs; parameterization parameters, initial conditions, and derived quantities) use the stricter SBML-identifier pattern `^[A-Za-z][A-Za-z0-9_]*$` (§3).
- The manifest has `spec_version` and every other artifact `schema_version`, all `const: "0.0.0"`; `$id`s use the placeholder base `https://example.org/ode-uq/0.0/`. A version bump touches every schema and example.
- Expression strings are data, not code (§5.1, conventions "Security"): they are core SBML Level 3 infix math, so parse them with libSBML's `parseL3FormulaWithSettings` using the settings of `L3` in `tools/validate.py`, and never `eval` them (note `sympy.sympify` uses `eval`). Single-argument `log` is invalid because libSBML reads it as base 10 and Antimony as natural; use `ln`, `log10`, or `log(b, x)`.

### Validator coverage is partial

Beyond schema validation, `tools/validate.py` checks:

- **References:** unique manifest IDs per artifact type, manifest/document ID agreement, an existing file behind every local href, declared `sha256` digests, and that the `*_id` references of simulations, parameterizations, runs, and results exist. A parameterization's simulation must share its `model_id` (§8), a run's simulation must be its parameterization's, and a result's parameterization must be its run's.
- **Model sources:** each model's `source` is read with libSBML, after rejecting Antimony `import` and translating Antimony with libAntimony, and libSBML consistency errors are reported (warnings are not). A source must be SBML Level 3 with no required package, no DOCTYPE, no algebraic rules, `delay`, or fast reactions, and kinetic-law math on every reaction. The model JSON's states must equal the source's ODE states, its parameters must be settable source symbols, and its outputs must be source symbols; source symbols without values must be model parameters or input-eligible.
- **Model agreement:** simulation `initial_conditions` keys equal the state IDs; each `inputs[].input_id` is an input-eligible source parameter that is not a model parameter; every source symbol without a value is set; `parameter_values`, `output.quantities`, and `events_enabled` name model parameters, model outputs or states, and source event `id`s.
- **Expressions:** every expression slot of simulations and parameterizations (§5.1) parses as core SBML Level 3 infix math with no undefined functions, `delay`, or `rateOf`.
- **Mappings and substitutions:** `variable_id` is a target variable and `model_quantity` a model output (skipped when the mapping has an `expression`); `parameters[].source` is a model parameter or `observation_error`; `initial_conditions[].source` is a state.
- **Units, as labels:** a mapped variable's unit equals the output's unless the mapping has `unit_conversion` or `expression`; observation CSV `unit` cells match their variable; simulation and target time units (target `time_unit`, else the project default) equal the model's.
- **CSVs:** the target CSV is read as UTF-8 with a header row (the only `encoding` and `header` the schema allows) and the descriptor's `delimiter` and `quotechar` (default `,` and `"`); a delimiter equal to the quotechar is an error and the file is not read (the schema refuses a line break, \n or \r, as either). Target variable `id`s are unique and each `lower_bound` is at most its `upper_bound`; the target CSV has the required columns, known `variable_id`s, numeric times, and `missing` cells that are exactly `true` or `false`. Values outside a variable's inclusive bounds print `WARNING <file>:<line>: ...` (rows whose `missing` cell is `true`, `missing_token` and empty cells, and censored rows, those whose `censoring` cell is neither empty nor `none`, are skipped; at most 5 lines per variable, then one `WARNING <file>: variable '<id>' has N values outside its bounds (M more than printed)` line with no line number) and do not change the exit code or the final `OK`/`FAILED` line. Result artifacts with role `parameter_draws`, `predictive_draws`, or `diagnostics` and a `text/csv` (or absent) `media_type` must have their §11 columns, the result's `run_id`, known IDs, `natural`/`transformed` scales, and finite decimal numbers (integer-valued `chain`/`draw`). Summaries and result CSVs may name parameterization parameters, initial conditions, or derived quantities; prediction `variable_id`s may be target variables or model states or outputs.

Cross-document checks skip documents that fail schema validation, and source cross-checks skip sources with errors, so fixing errors can reveal more. 
Not checked: which symbols expressions name, including likelihood parameter strings; 
libSBML warnings, including unit consistency inside sources; dimensional compatibility of units; 
agreement of model JSON units, names, and bounds with the source's unit definitions, names, and constraints; 
whether `media_type` agrees with `format`, and differences between libAntimony versions; 
remote (URI-scheme) hrefs, absent digests, `run.input_digests`, and path sandboxing; 
non-CSV result files; `index_column`, `scope_id`, `series_id`, and prediction `unit` values; 
observation values and censoring; 
time-domain bounds; 
and ID uniqueness within a document, other than target variable `id`s. 
Passing it does not imply conformance.

### Examples

`examples/` is a pharmacokinetic demo: two candidate models, one target, and a simulation, parameterization, run, and result for the two-compartment model. The two-compartment model's source is SBML (`models/two_compartment.xml`: reactions, assignment-rule outputs, constraints, compartment `Vc` exposed as a parameter, and input `dose`); the one-compartment model's is Antimony (`models/one_compartment.ant`: a rate rule and `var dose`). Keep both formats covered. The observations are intentionally asynchronous and nonuniform and include a missing row and a left-censored row; keep that coverage when editing.
