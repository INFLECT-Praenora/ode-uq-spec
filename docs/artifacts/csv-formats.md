# CSV Artifacts

## Observations
One row is one scalar observation. Required semantic columns are series, variable, time, and value. Variables need not share sampling times.

## Draws
One row is one parameter value from one draw and optional scope level. This long representation supports varying parameter sets and hierarchical effects.

## Predictions
One row is one scalar prediction at one requested time. `prediction_kind` distinguishes latent mean, noisy observation, state, residual, or other declared types.

## Diagnostics
One row is one scalar diagnostic. Threshold and status fields make machine interpretation explicit.
