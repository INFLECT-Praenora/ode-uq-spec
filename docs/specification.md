# ODE-UQ Normative Specification

## 1. Conformance language

The words **MUST**, **MUST NOT**, **REQUIRED**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative. JSON documents MUST validate against their declared schemas.

## 2. Architectural separation

A conforming package MUST treat **model specification** and **simulation configuration** as separate artifacts.

- A **model specification** references one SBML or Antimony **source** that defines the mathematical structure 
(state dynamics, rules, events, and constraints) and declares the **interface** other artifacts use: time unit, states, parameters, and outputs.
- A **simulation configuration** defines one executable realization of a named model: time domain, initial values, 
numerical parameter values, concrete input sources, solver controls, output schedule, and enabled events.

A model's JSON document MUST NOT contain solver settings, integration intervals, output grids, concrete input values, or initial-condition values. 
Its source MAY carry numeric values (initial amounts and concentrations, compartment sizes, parameter values, and initial assignments); 
these are nominal defaults that simulation configurations override (§6). A simulation configuration MUST reference exactly one `model_id`. 
Multiple simulation configurations MAY reference the same model.

## 3. Identifiers and references

Every named object has a stable `id` matching `^[A-Za-z][A-Za-z0-9_.-]*$` and a human-readable `name`. 
References use IDs rather than display names. IDs are unique within their artifact type and enclosing scope. 
Relative `href` values are resolved from the containing document.

IDs that expressions can name (§5.1) are also SBML identifiers and MUST match `^[A-Za-z][A-Za-z0-9_]*$`: 
model states, parameters, and outputs, and parameterization parameters, initial conditions, and derived quantities.

## 4. Project manifest

The project manifest declares `spec_version`, project metadata, default time unit, and references to models, simulations, 
targets, parameterizations, runs, and results. It MUST contain at least one model, simulation, target, and parameterization.

## 5. Model specification

A model artifact is a JSON document that references one **source** file holding the model's mathematics and declares 
the **interface** that simulations, parameterizations, and results name. 
The source is authoritative for the mathematics; the interface restates the symbols other artifacts use, with their units.

**Source.** `source` is an href reference with a required `format`, `sbml` or `antimony`. 
It SHOULD declare `media_type` (`application/sbml+xml` for SBML, `text/plain` for Antimony) and `sha256`.

- An SBML source MUST be an SBML Level 3 (Version 1 or 2) document without libSBML consistency errors. 
It MUST NOT require any Level 3 package (a package declared `required="true"`, which excludes `comp`) and MUST NOT contain a document type declaration. 
It MUST define an ODE system: no algebraic rules, no `delay` csymbol, no fast reactions, and kinetic-law math on every reaction. 
Events, constraints, function definitions, initial assignments, and `rateOf` are allowed; packages declared `required="false"` are ignored.
- An Antimony source means the flattened SBML that libAntimony produces for its main module 
(the module marked `*`; otherwise `__main` if the file has top-level statements, else the last module defined), 
and the SBML requirements apply to that translation. It MUST be self-contained: no `import`.

**Symbol classes.** Let V be the compartments, species, parameters, and species references of the source's model that have an `id`.

- *States* are the variables of rate rules and the species that are a reactant or product of some reaction and have `constant="false"` and `boundaryCondition="false"`.
- *Settable* symbols are the members of V that are neither states nor the variable of an assignment or rate rule.
- *Input-eligible* symbols are the parameters with `constant="false"` that are neither the variable of a rule nor the target of an event assignment.
- *Value-bearing* symbols are V and the reactions.
- *Valueless* symbols are settable symbols without a value (`size`, `initialAmount`, `initialConcentration`, `value`, or `stoichiometry`) or an initial assignment.

**Interface.** A model MUST declare:

- `time.unit`, the unit of the source's `time`;
- `states`, exactly the source's states;
- zero or more `parameters`, the settable symbols that simulations and parameterizations may set (compartments and species that are not states qualify);
- one or more `outputs`, value-bearing symbols that parameterizations map to observations. An output's formula is a source assignment rule.

Each entry gives the symbol's `name` and `unit`; states and parameters MAY give `bounds`. 
Entry IDs are the source's symbol IDs (§3), so source symbols whose IDs begin with `_` cannot be exposed. 
Every valueless symbol MUST be a declared parameter or input-eligible.

**Inputs, events, and invariants.** A model declares no inputs: its input-eligible parameters are the inputs a simulation may drive (§6). 
Events are the source's events, named by their SBML `id`. Invariants are the source's constraints.

### 5.1 Expression language

Expressions are UTF-8 strings of core SBML Level 3 infix math: the syntax of libSBML's Level 3 formula parser 
(`parseL3FormulaWithSettings`) with single-argument `log` disallowed, units on numbers disabled, 
SBML Level 3 Version 2 functions enabled, distrib package math disabled, and case-sensitive built-in names.

- Expressions contain decimal numbers, identifiers, parentheses, the operators `+ - * / ^`, comparisons `== != < > <= >=`, 
the logical operators `&& || !`, `piecewise`, and SBML's built-in functions, such as `exp ln log10 log(b, x) sqrt root abs floor ceil min max sin cos tan`.
- `log(x)` is invalid because tools disagree on its base (libSBML's Level 3 parser reads base 10, Antimony reads natural); write `ln(x)`, `log10(x)`, or `log(b, x)`.
- The reserved names `time pi exponentiale avogadro true false inf infinity nan notanumber` keep their built-in meanings; `time` is model time.
- Calls to any other function, `delay`, and `rateOf` are invalid.

Expressions are the string values of simulation `initial_conditions` and `parameter_values`, simulation `inputs[].expression`, 
parameterization `constraints`, `derived_quantities[].expression`, and `mappings[].expression`, 
and the string values of parameterization `initial` and, except for `custom` families, of `prior.parameters` and `likelihood.parameters`. 
Simulation expressions may name only value-bearing symbols of the model's source, and `time`. 
Implementations MUST reject undeclared symbols and MUST NOT execute expressions as program code.

## 6. Simulation configuration

A simulation configuration MUST define:

- `model_id`;
- `time_domain`, including start, end, and optionally a unit;
- one initial condition for every model state;
- a value, through `parameter_values` or `inputs`, for every valueless source symbol (§5);
- solver method and tolerances;
- output sampling policy and requested quantities.

A simulation denotes the model's source SBML (for Antimony, its translation) modified as follows:

1. Each `initial_conditions` and `parameter_values` entry replaces the symbol's initial value, 
and any initial assignment to it, with an initial assignment of the entry's number or expression.
2. Each `inputs` entry realizes an input-eligible source parameter that is not a model parameter: 
a `constant` realization replaces the parameter's value as in step 1, 
and a `table` or `expression` realization replaces any initial assignment to the parameter with an assignment rule that evaluates the realization at the current `time`.
3. If `events_enabled` is present, source events whose `id` it does not list are removed. 
Events without an `id` cannot be disabled; if `events_enabled` is absent, all events stay enabled.
4. Initial values take effect at `time_domain.start`, and the source's `time` equals simulation time 
(SBML alone starts at 0; this follows SED-ML's `initialTime`).

Settable symbols that a simulation does not set keep their source values, and a simulation need not realize every input-eligible parameter. 
Values are in the units the model declares, which SHOULD equal the source's; a species value is an amount if the species has `hasOnlySubstanceUnits="true"` 
and a concentration otherwise, and a compartment value is its initial size.

Input realizations may be constants, tables, or restricted expressions. 
Table inputs state columns, interpolation, and extrapolation. Output schedules may use target times, explicit times, a regular grid, or accepted solver steps.

A simulation configuration MUST NOT redefine equations, state declarations, parameter declarations, outputs, or units from the referenced model.

## 7. Target data

A target artifact names one multivariate dataset. Its canonical representation is UTF-8 long-form CSV with one scalar observation per row. 
Required semantic columns are `series_id`, `variable_id`, `time`, and `value`. Variables and series MAY have arbitrary, asynchronous, nonuniform times.

Optional columns include `observation_id`, `unit`, `missing`, `censoring`, `lower_limit`, `upper_limit`, `weight`, `group_id`, and `batch_id`. 
A `missing` cell is exactly `true` or `false`; a row whose `missing` cell is `true` is a missing row. Missing rows do not contribute to the likelihood. Censored rows contribute probability over the applicable interval.

Variable `id`s are unique within a target. A variable's optional `lower_bound` and `upper_bound` are inclusive limits on the quantity the variable measures, not on recorded values. Measurement error can place a recorded value outside them; such an observation remains data. Detection and quantification limits are expressed by censoring, not bounds. `lower_bound` MUST NOT exceed `upper_bound`.

## 8. Parameterization plan

A parameterization binds one `model_id`, one `simulation_id`, and one `target_id`. The simulation's `model_id` MUST equal the parameterization's `model_id`.

The artifact declares free, fixed, hierarchical, and nuisance parameters; domains and transforms; priors; output-to-observation mappings; 
likelihoods; estimable initial conditions; constraints; derived quantities; inference objective; and requested UQ products.

Parameter estimates override corresponding values in the referenced simulation configuration during evaluation. 
Estimated initial conditions override its initial-condition entries. The overrides apply before the simulation modifies the source (§6): 
estimates take precedence over simulation values, which take precedence over the source's nominal values. 
These substitutions MUST NOT mutate the source simulation artifact.

Supported core transforms are `identity`, `log`, `log10`, `logit`, and `softplus`. 
Supported likelihoods are `normal`, `lognormal`, `student_t`, `poisson`, `negative_binomial`, `binomial`, and `custom`.

## 9. Inference run

A run references a parameterization and simulation configuration and records implementation, algorithm settings, seeds, timestamps, 
source revision, environment, and status. Solver settings reside in the simulation configuration. 
A run MAY record explicit `simulation_overrides`; these must be preserved as provenance and must not silently alter the referenced artifact.

## 10. UQ result bundle

Results reference the run and parameterization that produced them. 
Products may include point estimates, confidence or credible intervals, parameter draws, covariance or correlation matrices, 
profile likelihoods, bootstrap replicates, predictive draws, residuals, convergence diagnostics, and calibration diagnostics.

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

Unknown extension fields begin with `x-` and MUST NOT change core semantics. 
Referenced artifacts, including model sources, SHOULD provide media type and SHA-256 digest.

Validation levels are: syntax, reference integrity, semantic consistency, numerical readiness, and reproducibility. 
Semantic checks include model/source agreement (states, parameters, outputs, and events), complete initial conditions, 
valid input realizations, mapping validity, unit compatibility, and valid parameter substitutions. 
Numerical readiness includes a value for every valueless source symbol.
