# Project Manifest

**Artifact:** `project.json`  
**Schema:** `schemas/project.schema.json`

The manifest is the package entry point. It independently indexes model specifications and simulation configurations, followed by targets, parameterizations, runs, and results. 
This makes model reuse and scenario comparison explicit.

A consumer validates the manifest, resolves each `href`, checks document IDs, loads each model's SBML or Antimony source, verifies every simulation's `model_id`, 
and then checks parameterization and run references.
