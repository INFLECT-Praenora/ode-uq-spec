# Conventions

## File encoding and serialization

JSON, Markdown, and model source files are UTF-8. JSON uses no comments, duplicate keys, NaN, or infinity. 
CSV is UTF-8 with a header row; the descriptor declares delimiter, quote character (which must differ from the delimiter), missing token, 
and time/value column names. Readers parse the CSV with the declared delimiter and quote character. Neither is a line break.

## Units

Units are strings intended for a unit-aware implementation. Use one consistent unit vocabulary per project. 
`1` denotes dimensionless quantities. Offset units require explicit conversion metadata. 
The validator treats units as labels; numerical implementations must perform dimensional compatibility checks. 
Model sources may also carry SBML unit definitions. 
The units a model's JSON declares should agree with them, which the validator does not check.

## Time

Target times and model time use the declared project time unit unless overridden. 
Times need not be sorted in data files, although sorting by `series_id`, `variable_id`, and `time` is recommended. 
Repeated times are allowed as separately identified replicate observations. 
A simulation's initial values take effect at its `time_domain.start`, 
and a model source's `time` equals simulation time, although SBML on its own starts at 0 (specification §6).

## Scalar-valued observations

Every observation row contains exactly one scalar value. 
A vector-valued instrument output is represented as multiple `variable_id` values, possibly at the same time.

## Null, missing, and censored values

JSON uses `null` only where the schema permits it. In CSV, an empty value with `missing=true` is missing; a `missing` cell is exactly `true` or `false`. 
A censored value may be empty if the applicable limit is supplied. Missingness and censoring are separate concepts.

## Numerical precision

Writers SHOULD preserve at least 15 significant decimal digits for binary64-origin values. 
Consumers MUST NOT infer uncertainty from printed precision.

## Security

Expression strings and model sources are data, not code. 
Parse expressions with an SBML Level 3 infix parser (specification §5.1), 
never by evaluating them as program code (Python's `eval`, or `sympy.sympify`, which uses it). 
Model sources must not contain XML document type declarations, which enable entity-expansion attacks, 
and Antimony sources must not `import` other files. 
Check for `import` before translating, because libAntimony opens imported files. 
Artifact paths should be normalized and sandboxed. Remote retrieval should verify declared hashes.
