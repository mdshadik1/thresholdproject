# ThresholdLab Function Reference (`docs/phase_notes.md`)

Plain-English summary of every core function: what it does and why it exists.

## `src/simulator.py`
- **`simulate_experiment(...)`**: Generates a reproducible user-level experiment DataFrame (`control` at ₹199 vs `treatment` at ₹149) with lognormal cart values, threshold bunching, basket shrink, optional Sample Ratio Mismatch (SRM), and decaying week-1 novelty lift. Used so every statistical test and economic model can be stress-tested without production data.

## `src/stats_engine.py`
- **`sample_size_two_proportions(baseline, mde, alpha, power)`**: Calculates how many users per variant are needed to detect a target conversion lift at given Type I and Type II error rates. Prevents underpowered experiments.
- **`srm_check(n_control, n_treatment, expected_ratio)`**: Runs a chi-square goodness-of-fit test on group counts against the intended 50/50 split. Catches randomization or logging bugs before any metric is trusted.
- **`conversion_ztest(df)`**: Runs a two-proportion z-test on user conversion with a 95% Wald confidence interval. Measures the primary volume impact of lowering the threshold.
- **`aov_test(df)`**: Compares Average Order Value among converted users using both Welch's t-test and Mann-Whitney U, plus Cohen's d. Because cart values are right-skewed and bunched, pairing parametric and non-parametric tests avoids misleading p-values.
- **`margin_test(df)`**: Evaluates contribution margin per order (`cart_value * commission - delivery_cost - discount`) as a guardrail metric, alongside margin per user. Ensures conversion gains do not silently destroy unit economics.
- **`cuped_adjust(df, metric, covariate)`**: Reduces metric variance by regressing out `pre_period_orders` (Controlled-experiment Using Pre-Experiment Data). Tightens confidence intervals without needing more traffic.
- **`bunching_summary(df)`**: Measures the share of orders falling within ₹20 above ₹149 and ₹199 in each group. Quantifies how strongly customers pad or shrink baskets around the free-delivery threshold.
- **`segment_effects(df, by)`**: Computes conversion lift across user segments (e.g., `city_tier`) and applies Benjamini-Hochberg FDR correction. Controls false discoveries when slicing results across multiple subgroups.

## `src/validation.py`
- **`validate_type1_error(...)`**: Runs 1,000+ null simulations (`true_conv_lift=0`) to verify the empirical false-positive rate stays near 5%. Confirms the z-test is properly calibrated.
- **`validate_empirical_power(...)`**: Simulates experiments sized via `sample_size_two_proportions` under a known lift to verify empirical power matches the 80% target. Confirms the power formula and simulator agree.
- **`obf_p_boundaries(n_looks, alpha)`**: Computes O'Brien-Fleming-style alpha-spending p-value boundaries across interim daily looks. Makes early stopping strict while preserving ~5% overall false-positive rate.
- **`validate_peeking_and_obf(...)`**: Compares naive daily peeking (`p < 0.05`) against O'Brien-Fleming boundaries across 14 days. Demonstrates why peeking inflates false positives and how alpha spending fixes it.
- **`save_validation_charts(...)` / `run_all_validations(...)`**: Executes all three validation studies and saves diagnostic plots to `docs/charts/`.

## `src/economics.py`
- **`break_even_lift(...)`**: Computes the minimum absolute conversion lift needed so higher order volume offsets lower per-order margin. Gives product/finance a single threshold to judge profitability.
- **`annualized_impact(...)`**: Projects base, best, and worst annual ₹ contribution margin impact using the conversion and margin 95% confidence intervals. Translates statistical output into P&L terms.
- **`sensitivity_table(df, ...)`**: Builds a 2D matrix of annual ₹ impact across delivery costs and conversion lifts. Shows how robust the decision is to rider-cost inflation.
- **`decision(...)`**: Outputs `SHIP`, `DON'T SHIP`, or `ITERATE` with plain-English reasoning based on SRM, conversion significance, margin guardrail, and net ₹ impact.
