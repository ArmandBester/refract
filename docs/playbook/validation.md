## 7. Statistical validation protocol

1. **Reference hierarchy:** published textbook worked examples, then R, then SciPy and statsmodels. Store golden data in backend/tests/golden/\<analysis\>/ as input CSV, expected JSON, and a source citation.
2. **Generate expected values with R scripts committed to the repo.** The agent must never hand-type expected numbers from memory.
3. **Tolerances:** about 1e-8 relative for closed-form results, about 1e-4 for iterative fits. Document each choice.
4. **Property tests (Hypothesis):** results are unchanged by row shuffling; P values stay in \[0, 1\]; confidence intervals contain the estimate; a paired t test equals a one-sample t test on the differences.
5. **Edge cases:** missing values, unequal group sizes, zero variance, ties, n of 2, perfect separation, non-convergence. Each must return a clear message, not an exception.
6. **Matching Prism numerically is not a requirement.** Being correct and documented is. Where you adopt a convention from Prism’s published guides, cite the published method rather than reverse-engineering the software.
7. **Never claim validation that was not done.** Each docs/stats page lists exactly what the analysis was checked against.
