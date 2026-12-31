# ADR 0011: Robust regression evaluation

## Status
Proposed (evaluation only; not implemented)

## Context
The refit workflow removes flagged points and refits ordinary least squares (OLS).
Some users need regression results that are resistant to outliers without deleting
points.

## Options evaluated

1. statsmodels RLM (robust linear model).
   - License: BSD, compatible with AGPL-3.0.
   - Fits M-estimators such as Huber and Tukey bisquare.
   - Reuses the same design matrix and summary style as the existing OLS code.
   - Provides standard errors and confidence intervals.
   - Downside: influence diagnostics and outlier thresholds differ from R
     `influence.measures`, so golden tests would need new reference values.

2. scikit-learn HuberRegressor.
   - License: BSD, compatible.
   - Simple to call.
   - Downside: no confidence intervals or p-values; would need custom
     inference, which conflicts with the project's golden-test approach.

3. scikit-learn TheilSenRegressor.
   - License: BSD, compatible.
   - High breakdown point; good for many outliers.
   - Downside: slow for larger data sets and no native inference.

4. scikit-learn RANSACRegressor.
   - License: BSD, compatible.
   - Good for gross outliers.
   - Downside: stochastic, hard to reproduce exactly; not suited to golden tests.

## Recommendation
If robust regression is added later, start with statsmodels RLM using a Huber
M-estimator. It keeps inference and confidence intervals, which the app already
shows for OLS. Keep it as a separate analysis or an explicit option, not a
replacement for OLS. Do not mix it with the point-omission refit workflow.

## Consequences
- No code changes now.
- New golden tests and docs would be required before shipping.