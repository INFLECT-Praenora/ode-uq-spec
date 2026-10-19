# ODE-UQ Normative Specification

## 1. Conformance language

The words **MUST**, **MUST NOT**, **REQUIRED**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative. JSON documents MUST validate against their declared schemas.

## 2. Architectural separation

A conforming package MUST treat **model specification** and **simulation configuration** as separate artifacts.

- A **model specification** defines mathematical structure: time symbol and unit, state and parameter declarations, input declarations, derivatives, outputs, events, and invariants.
- A **simulation configuration** defines one executable realization of a named model: time domain, initial values, numerical parameter values, concrete input sources, solver controls, output schedule, and enabled events.

A model artifact MUST NOT contain solver settings, integration intervals, output grids, concrete input values, or initial-condition values. A simulation configuration MUST reference exactly one `model_id`. Multiple simulation configurations MAY reference the same model.

## 3. Identifiers and references

Every named object has a stable `id` matching `^[A-Za-z][A-Za-z0-9_.-]*$` and a human-readable `name`. References use IDs rather than display names. IDs are unique within their artifact type and enclosing scope. Relative `href` values are resolved from the containing document.

## 4. Project manifest

The project manifest declares `spec_version`, project metadata, default time unit, and references to models, simulations, targets, parameterizations, runs, and results. It MUST contain at least one model, simulation, target, and parameterization.

## 5. Model specification

A model MUST declare:

- independent variable `time` and its unit;
- one or more scalar states;
- zero or more scalar parameters;
- zero or more scalar input symbols;
- one derivative expression for every state;
- one or more scalar outputs;
- optional mathematical events and invariants.

Inputs in the model are symbolic declarations only. Their constants, tables, interpolation policies, or expressions belong to simulation configurations. Initial conditions are also excluded because they characterize a simulation scenario, not the ODE vector field.

### 5.1 Expression language

Expressions are UTF-8 strings containing decimal numbers, declared symbols, parentheses, operators `+ - * / **`, and allow-listed functions `exp log log10 sqrt abs min max sin cos tan`. Boolean event expressions may use comparisons and `and`, `or`, and `not`. Implementations MUST reject undeclared symbols and MUST NOT execute arbitrary code.

## 6. Simulation configuration

A simulation configuration MUST define:

- `model_id`;
- `time_domain`, including start, end, and optionally a unit;
- one initial condition for every model state;
- a concrete or symbolic value for each model parameter required at simulation time;
- one realization for every model input;
- solver method and tolerances;
- output sampling policy and requested quantities.

Input realizations may be constants, tables, or restricted expressions. Table inputs state columns, interpolation, and extrapolation. Output schedules may use target times, explicit times, a regular grid, or accepted solver steps. Simulation values may be symbolic when a parameterization supplies them during inference.

A simulation configuration MUST NOT redefine equations, state declarations, parameter declarations, outputs, or units from the referenced model.

## 7. Target data

A target artifact names one multivariate dataset. Its canonical representation is UTF-8 long-form CSV with one scalar observation per row. Required semantic columns are `series_id`, `variable_id`, `time`, and `value`. Variables and series MAY have arbitrary, asynchronous, nonuniform times.

Optional columns include `observation_id`, `unit`, `missing`, `censoring`, `lower_limit`, `upper_limit`, `weight`, `group_id`, and `batch_id`. Missing rows do not contribute to the likelihood. Censored rows contribute probability over the applicable interval.

## 8. Parameterization plan

A parameterization binds one `model_id`, one `simulation_id`, and one `target_id`. The simulation's `model_id` MUST equal the parameterization's `model_id`.

The artifact declares free, fixed, hierarchical, and nuisance parameters; domains and transforms; priors; output-to-observation mappings; likelihoods; estimable initial conditions; constraints; derived quantities; inference objective; and requested UQ products.

Parameter estimates override corresponding values in the referenced simulation configuration during evaluation. Estimated initial conditions override its initial-condition entries. These substitutions MUST NOT mutate the source simulation artifact.

Supported core transforms are `identity`, `log`, `log10`, `logit`, and `softplus`. Supported likelihoods are `normal`, `lognormal`, `student_t`, `poisson`, `negative_binomial`, `binomial`, and `custom`.

## 9. Inference run

A run references a parameterization and simulation configuration and records implementation, algorithm settings, seeds, timestamps, source revision, environment, and status. Solver settings reside in the simulation configuration. A run MAY record explicit `simulation_overrides`; these must be preserved as provenance and must not silently alter the referenced artifact.

## 10. UQ result bundle

Results reference the run and parameterization that produced them. Products may include point estimates, confidence or credible intervals, parameter draws, covariance or correlation matrices, profile likelihoods, bootstrap replicates, predictive draws, residuals, convergence diagnostics, and calibration diagnostics.

Intervals identify `level`, `kind`, and `method`. Draw files state natural or transformed scale and identify chain, draw, or replicate as applicable.

## 11. Canonical tabular formats

Observation CSV:

```text
observation_id,series_id,variable_id,time,value,unit,missing,censoring,lower_limit,upper_limit,weight,group_id,batch_id
```

Parameter draws CSV:

```text
run_id,chain,draw,parameter_id,scope_id,value,scale,weight
```

Predictions CSV:

```text
run_id,draw,series_id,variable_id,time,prediction_kind,value,unit
```

Diagnostics CSV:

```text
run_id,diagnostic_id,parameter_id,scope_id,value,threshold,status
```

## 12. Extensions, integrity, and validation

Unknown extension fields begin with `x-` and MUST NOT change core semantics. Referenced artifacts SHOULD provide media type and SHA-256 digest.

Validation levels are: syntax, reference integrity, semantic consistency, numerical readiness, and reproducibility. Semantic checks include model/simulation agreement, complete initial conditions, declared inputs, mapping validity, unit compatibility, and valid parameter substitutions.
