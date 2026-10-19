# Result Artifact

**Schema:** `schemas/result.schema.json`

A result indexes UQ products from one run. Summaries may be embedded for compact results; large draws, predictions, residuals, or diagnostics are referenced as files. Every interval declares its interpretation, level, and method. `completeness` states whether the bundle is final, partial, or failed.
