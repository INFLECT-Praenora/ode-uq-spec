# Conventions

## File encoding and serialization

JSON and Markdown files are UTF-8. JSON uses no comments, duplicate keys, NaN, or infinity. CSV is UTF-8 with a header row; the descriptor declares delimiter, quote character, missing token, and time/value column names.

## Units

Units are strings intended for a unit-aware implementation. Use one consistent unit vocabulary per project. `1` denotes dimensionless quantities. Offset units require explicit conversion metadata. The validator treats units as labels; numerical implementations must perform dimensional compatibility checks.

## Time

Target times and model time use the declared project time unit unless overridden. Times need not be sorted in source files, although sorting by `series_id`, `variable_id`, and `time` is recommended. Repeated times are allowed as separately identified replicate observations.

## Scalar-valued observations

Every observation row contains exactly one scalar value. A vector-valued instrument output is represented as multiple `variable_id` values, possibly at the same time.

## Null, missing, and censored values

JSON uses `null` only where the schema permits it. In CSV, an empty value with `missing=true` is missing. A censored value may be empty if the applicable limit is supplied. Missingness and censoring are separate concepts.

## Numerical precision

Writers SHOULD preserve at least 15 significant decimal digits for binary64-origin values. Consumers MUST NOT infer uncertainty from printed precision.

## Security

Equation strings are data, not code. Parsers must use an allow-listed expression grammar. Artifact paths should be normalized and sandboxed; remote retrieval should verify declared hashes.
