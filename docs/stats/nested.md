# Nested mixed model (nested t test / nested one-way ANOVA)

The nested analysis fits a random-intercept mixed model to a Grouped table.
Each group is a treatment condition, each column inside a group is a nested
subcolumn (replicate), and the rows are technical replicates.

## Model

`Inductive ~ Condition + (1 | subcolumn)` where `subcolumn` is the
interaction of condition and replicate column. Fitted by maximum likelihood
(ML) or restricted maximum likelihood (REML) using statsmodels `MixedLM`
(Powell optimizer). Results are checked against `nlme::lme` with golden
tests.

Limits: near-zero subcolumn variance is treated as a boundary case; the
Powell optimizer may report convergence warnings there. Fixed-effect
degrees of freedom use the subcolumn count minus the number of conditions.

## Results

- Group and subcolumn summaries, including per-group subcolumn spread.
- Fixed effects (estimated condition means) with standard errors.
- Variance components for subcolumns and residual.
- Residual and normal Q-Q diagnostic plots.
- Likelihood-ratio test for the condition effect.
- Pairwise condition contrasts with adjusted p-values.
- Assumption checks for residual normality and homogeneity of variance.

## Parameters

- `alpha`: significance level.
- `confidence_level`: confidence level for contrast intervals.
- `adjustment`: p-value adjustment for pairwise contrasts (`holm`,
  `bonferroni`, or `none`).
- `reml`: use restricted maximum likelihood instead of maximum likelihood.

## ML versus REML

Use ML when you need the likelihood-ratio test for the condition effect.
Use REML when you want less biased variance estimates for a fixed model;
REML does not support the likelihood-ratio test for fixed effects, so the
omnibus test is not reported in that case.
