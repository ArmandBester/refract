# Safe equation expressions

User-defined nonlinear equations are evaluated by a small safe AST evaluator in
`backend/app/fitting/safe_expr.py`. Python parses the text, validates the tree,
and compiles it to a callable over NumPy arrays. Python never calls `eval` or
`exec`.

## Expression contract

- The expression is the right-hand side only. The result formula is
  `Y = <expression>`, with equation label `user-defined equation`.
- The trimmed expression must be non-empty and at most 500 characters.
- The expression may have at most 100 AST nodes and a maximum depth of 20.
- A custom equation requires 1 to 8 declared parameters. Parameter names must
  match `[A-Za-z_][A-Za-z0-9_]*`, be at most 32 characters, be unique, and must
  not be reserved names (`X`, `pi`, or an allowed function name).
- Every declared parameter must appear in the expression.
- Every name in the expression must be `X`, `pi`, or a declared parameter.

## Allowed syntax

- Numeric finite constants and names (`X`, `pi`, parameters).
- Binary `+`, `-`, `*`, `/`, and `**`, and unary `+` and `-`.
- One-positional-argument calls to `exp`, `log`, `log10`, `sqrt`, `abs`, `sin`,
  `cos`, `tan`, `arcsin`, `arccos`, `arctan`, `sinh`, `cosh`, and `tanh`.
- `exp` clips its argument to `[-700, 700]` before evaluation.

Keywords, attribute access, subscripts, lambdas, comparisons, conditionals,
strings, star arguments, unknown function names, and other syntax are rejected.
This is not a general expression language.

## Runtime behavior

Curve evaluation uses the same array X values and current parameter values.
Scalar results are broadcast to the X shape. A non-finite value, invalid
domain, or evaluation error makes the fit unavailable with the existing
plain-language note (`The curve could not be evaluated with these data and
starting values.`). Validation errors in the expression or parameter names
return HTTP 422 before fitting.

## Current use

Custom equations are supported for ordinary separate nonlinear regression,
shared-parameter global nonlinear regression, separate and global nonlinear
model comparison, nonlinear parameter comparison, and XY nonlinear graphs, with
fixed values, bounds, weighting, interpolation, ROUT robust fitting for separate
unweighted fits, and Wald or profile confidence intervals. Model comparison allows either or both models to use a custom
equation. Nonlinear parameter comparison fits the same custom equation to both
datasets with the same fixed values, bounds, and required starts, and still uses
Wald intervals. XY graphs use one Y column for separate fits, or multiple Y
columns with shared parameters. Explicit initial values are required for every
free parameter; the backend does not compute automatic starts for custom
equations. ROUT is available only for separate unweighted fits.

Projects can also store up to 50 named saved custom equations. Each entry keeps
only the name, expression, and ordered parameter names; names are unique per
project (case-insensitive) and at most 120 characters. Forms copy an entry, but
initial values and fit options stay explicit. Saved analyses and graph settings
keep their own copies, so editing or deleting a saved entry does not change
existing requests or results. CRUD lives in
`backend/app/services/custom_equations.py` and
`backend/app/api/custom_equations.py`; API tests live in
`backend/tests/api/test_custom_equations.py`.

The unit tests live in `backend/tests/unit/test_safe_expr.py` and
`backend/tests/unit/test_nonlinear_regression_custom.py`.
`backend/tests/unit/test_xy_graphs.py` covers custom XY graphs. Golden separate
fits and graph curves live in `backend/tests/golden/nonlinear_custom/` and
include profile-interval, interpolation, and ROUT cases. Golden shared global fits and
graph curves live in `backend/tests/golden/nonlinear_custom_global/` and include
a shared profile case and a shared interpolation case. The separate model comparison fixture in
`backend/tests/golden/nonlinear_model_comparison/` and the global comparison
fixture in `backend/tests/golden/global_nonlinear_model_comparison/`
include custom versus built-in, custom versus custom, and bounded custom cases.
The parameter comparison fixture in
`backend/tests/golden/nonlinear_parameter_comparison/` includes a custom linear
case and a custom decay case with a fixed parameter and bounds. All compare
against base R `nls()`, using Wald or profile confidence intervals and
interpolation where the fixture cases request them.
