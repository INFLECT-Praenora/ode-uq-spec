# Model Specification Artifact

**Schema:** `schemas/model.schema.json`

A model artifact pairs one **source** file, written in SBML or Antimony, with a JSON **interface**. 
The source holds the mathematics: state dynamics (reactions or rate rules), assignment rules, events, and constraints. 
The interface restates, with units, the symbols other artifacts name: the time unit, the states, the parameters that 
simulations and parameterizations may set (with optional bounds), and the outputs that parameterizations map to observations. 
The normative rules are in specification §5.

The model deliberately excludes initial values, parameter values for a particular experiment, integration interval, 
input realization, solver method, tolerances, and output grid. Those belong to a simulation configuration. 
Values in the source are nominal defaults: a simulation replaces them for the symbols it sets (an initial condition for every state, parameter values, and input realizations), 
and a parameterization's estimates replace the simulation's values. This separation allows one model to be reused across experiments, parameterizations, and numerical strategies.

| ODE-UQ | SBML | Antimony |
|---|---|---|
| Time and `time.unit` | `time` csymbol; model `timeUnits` | `time`; `unit time_unit = hour` |
| State | species changed by reactions (neither constant nor boundary), or the variable of a rate rule | `J1: A -> B; k*A`; `x' = -k*x` |
| Parameter | compartment, parameter, or non-state species that no rule sets | `k = 0.5`; `compartment C = 1`; boundary species `$S` |
| Input, realized by a simulation | parameter with `constant="false"` that no rule or event assignment sets | `var u` |
| Output | any symbol with a value, usually an assignment rule's variable | `y := A + B` |
| Event | event; it needs an `id` to appear in `events_enabled` | `E1: at (time >= 2): A = A + u` |
| Invariant | constraint | `constraint: A >= 0` |
| Nominal value | `initialAmount`, `initialConcentration`, `size`, `value`, or an initial assignment | `A = 0`; `x = dose` |

- **Inputs.** The model JSON declares none. A simulation may drive any input-eligible parameter with a constant, a table, or an expression; 
parameters it does not drive keep their source values. Antimony makes a parameter constant unless a rule or event sets it, so declare inputs with `var`.
- **Valueless symbols.** A settable symbol with no value and no initial assignment must be a declared parameter or an input, and every simulation must set it. 
libAntimony turns an undefined name into such a parameter, so this rule also catches misspellings.
- **IDs and units.** Interface IDs are the source's symbol IDs and match `^[A-Za-z][A-Za-z0-9_]*$`. 
Interface units are labels in the project's unit vocabulary and should agree with the source's unit definitions. 
SBML forbids redefining base units such as `litre` and `second`; use them directly.
- **Antimony versions.** An Antimony source means its translation by libAntimony, which can change between releases. 
Runs that use one should record the libAntimony version in `implementation.environment`, and fitted models may prefer SBML.

In the examples, `models/two_compartment.xml` is SBML: reactions move amounts between compartments, assignment rules define the outputs, 
constraints state the invariants, compartment `Vc` is exposed as a parameter, and `dose` is an input. 
`models/one_compartment.ant` is Antimony: a rate rule, an assignment-rule output, `var dose`, and `time_unit`.
