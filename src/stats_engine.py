"""Statistical testing, CUPED variance reduction, and diagnostics engine."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest


def sample_size_two_proportions(
    baseline: float,
    mde: float,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    """Compute required sample size per group for a two-proportion z-test.

    Uses the standard normal approximation with pooled variance under H0
    and unpooled variance under H1.

    Parameters
    ----------
    baseline : float
        Baseline conversion rate in control (0 < baseline < 1).
    mde : float
        Minimum detectable absolute difference (e.g. 0.015 for +1.5 pp).
    alpha : float
        Two-sided significance level.
    power : float
        Target statistical power (1 - beta).

    Returns
    -------
    int
        Required sample size per variant (rounded up).
    """
    if not (0 < baseline < 1):
        raise ValueError("baseline must be strictly between 0 and 1.")
    if mde == 0:
        raise ValueError("mde must be non-zero.")

    p1 = baseline
    p2 = baseline + mde
    if not (0 < p2 < 1):
        raise ValueError("baseline + mde must be strictly between 0 and 1.")

    p_bar = 0.5 * (p1 + p2)
    z_alpha = stats.norm.ppf(1.0 - alpha / 2.0)
    z_beta = stats.norm.ppf(power)

    numerator = (
        z_alpha * np.sqrt(2.0 * p_bar * (1.0 - p_bar))
        + z_beta * np.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    ) ** 2
    n_per_group = numerator / ((p2 - p1) ** 2)
    return int(np.ceil(n_per_group))


def srm_check(
    n_control: int,
    n_treatment: int,
    expected_ratio: float = 0.5,
    alpha: float = 0.001,
) -> dict[str, Any]:
    """Run a chi-square goodness-of-fit test for Sample Ratio Mismatch (SRM).

    Parameters
    ----------
    n_control : int
        Observed user count in control.
    n_treatment : int
        Observed user count in treatment.
    expected_ratio : float
        Expected share of traffic assigned to treatment (default 0.5).
    alpha : float
        Strict p-value threshold for flagging SRM (default 0.001).

    Returns
    -------
    dict
        Counts, observed shares, chi2 statistic, p_value, and srm_detected flag.
    """
    total = n_control + n_treatment
    if total <= 0:
        raise ValueError("Total sample size must be positive.")

    expected_trt = total * expected_ratio
    expected_ctrl = total * (1.0 - expected_ratio)

    chi2_stat, p_value = stats.chisquare(
        f_obs=[n_control, n_treatment],
        f_exp=[expected_ctrl, expected_trt],
    )

    return {
        "n_control": int(n_control),
        "n_treatment": int(n_treatment),
        "control_share": float(n_control / total),
        "treatment_share": float(n_treatment / total),
        "expected_ratio": float(expected_ratio),
        "chi2_stat": float(chi2_stat),
        "p_value": float(p_value),
        "srm_detected": bool(p_value < alpha),
    }


def conversion_ztest(df: pd.DataFrame, alpha: float = 0.05) -> dict[str, Any]:
    """Two-proportion z-test for conversion rate with Newcombe/Wald CI.

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame with `group` and `converted` columns.
    alpha : float
        Two-sided significance level.

    Returns
    -------
    dict
        Control/treatment conversion rates, absolute lift, CI, z-stat, and p-value.
    """
    ctrl = df[df["group"] == "control"]["converted"]
    trt = df[df["group"] == "treatment"]["converted"]

    n_ctrl = int(len(ctrl))
    n_trt = int(len(trt))
    x_ctrl = int(ctrl.sum())
    x_trt = int(trt.sum())

    p_ctrl = x_ctrl / n_ctrl
    p_trt = x_trt / n_trt
    diff = p_trt - p_ctrl

    z_stat, p_value = proportions_ztest(
        count=[x_trt, x_ctrl],
        nobs=[n_trt, n_ctrl],
        alternative="two-sided",
    )

    ci_low, ci_high = confint_proportions_2indep(
        count1=x_trt,
        nobs1=n_trt,
        count2=x_ctrl,
        nobs2=n_ctrl,
        method="wald",
        alpha=alpha,
    )

    return {
        "control_rate": float(p_ctrl),
        "treatment_rate": float(p_trt),
        "diff": float(diff),
        "rel_lift": float(diff / p_ctrl) if p_ctrl > 0 else 0.0,
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "z_stat": float(z_stat),
        "p_value": float(p_value),
        "significant": bool(p_value < alpha),
    }


def aov_test(df: pd.DataFrame, alpha: float = 0.05) -> dict[str, Any]:
    """Compare Average Order Value (converted users) via Welch t-test and Mann-Whitney.

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame with `group`, `converted`, and `cart_value`.
    alpha : float
        Two-sided significance level.

    Returns
    -------
    dict
        Group means/medians, diff, Welch CI, t-test p-value, Mann-Whitney p-value,
        and Cohen's d effect size.
    """
    orders = df[df["converted"] == 1]
    ctrl = orders[orders["group"] == "control"]["cart_value"].to_numpy(dtype=float)
    trt = orders[orders["group"] == "treatment"]["cart_value"].to_numpy(dtype=float)

    mean_ctrl = float(np.mean(ctrl))
    mean_trt = float(np.mean(trt))
    diff = mean_trt - mean_ctrl

    t_stat, welch_p = stats.ttest_ind(trt, ctrl, equal_var=False)

    # Welch-Satterthwaite degrees of freedom for CI
    v1 = np.var(trt, ddof=1) / len(trt)
    v2 = np.var(ctrl, ddof=1) / len(ctrl)
    se = float(np.sqrt(v1 + v2))
    df_welch = ((v1 + v2) ** 2) / ((v1**2) / (len(trt) - 1) + (v2**2) / (len(ctrl) - 1))
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=df_welch))
    ci_low = diff - t_crit * se
    ci_high = diff + t_crit * se

    u_stat, mw_p = stats.mannwhitneyu(trt, ctrl, alternative="two-sided")

    # Pooled SD for Cohen's d
    pooled_sd = float(
        np.sqrt(
            ((len(trt) - 1) * np.var(trt, ddof=1) + (len(ctrl) - 1) * np.var(ctrl, ddof=1))
            / (len(trt) + len(ctrl) - 2)
        )
    )
    cohens_d = float(diff / pooled_sd) if pooled_sd > 0 else 0.0

    return {
        "control_mean": mean_ctrl,
        "treatment_mean": mean_trt,
        "control_median": float(np.median(ctrl)),
        "treatment_median": float(np.median(trt)),
        "diff": float(diff),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "t_stat": float(t_stat),
        "welch_p_value": float(welch_p),
        "mann_whitney_u": float(u_stat),
        "mann_whitney_p_value": float(mw_p),
        "cohens_d": cohens_d,
        "significant": bool(welch_p < alpha),
    }


def margin_test(df: pd.DataFrame, alpha: float = 0.05) -> dict[str, Any]:
    """Evaluate the guardrail metric: contribution margin per order (and per user).

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame with `group`, `converted`, and `margin`.
    alpha : float
        Two-sided significance level.

    Returns
    -------
    dict
        Margin per order for control/treatment, diff, 95% CI, p-value, and
        whether a statistically significant margin drop occurred.
    """
    orders = df[df["converted"] == 1]
    ctrl_ord = orders[orders["group"] == "control"]["margin"].to_numpy(dtype=float)
    trt_ord = orders[orders["group"] == "treatment"]["margin"].to_numpy(dtype=float)

    mean_ctrl = float(np.mean(ctrl_ord))
    mean_trt = float(np.mean(trt_ord))
    diff = mean_trt - mean_ctrl

    t_stat, p_value = stats.ttest_ind(trt_ord, ctrl_ord, equal_var=False)
    v1 = np.var(trt_ord, ddof=1) / len(trt_ord)
    v2 = np.var(ctrl_ord, ddof=1) / len(ctrl_ord)
    se = float(np.sqrt(v1 + v2))
    df_welch = ((v1 + v2) ** 2) / (
        (v1**2) / (len(trt_ord) - 1) + (v2**2) / (len(ctrl_ord) - 1)
    )
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df=df_welch))

    # Also compute margin per user (captures conversion + basket effect combined)
    ctrl_user_margin = float(df[df["group"] == "control"]["margin"].mean())
    trt_user_margin = float(df[df["group"] == "treatment"]["margin"].mean())

    return {
        "control_margin_per_order": mean_ctrl,
        "treatment_margin_per_order": mean_trt,
        "diff_per_order": float(diff),
        "ci_low": float(diff - t_crit * se),
        "ci_high": float(diff + t_crit * se),
        "t_stat": float(t_stat),
        "p_value": float(p_value),
        "guardrail_breached": bool((p_value < alpha) and (diff < 0)),
        "control_margin_per_user": ctrl_user_margin,
        "treatment_margin_per_user": trt_user_margin,
        "diff_per_user": float(trt_user_margin - ctrl_user_margin),
    }


def cuped_adjust(
    df: pd.DataFrame,
    metric: str = "converted",
    covariate: str = "pre_period_orders",
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Apply CUPED variance reduction using a pre-experiment covariate.

    Y_cuped = Y - theta * (X - mean(X)), where theta = Cov(Y, X) / Var(X).

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame.
    metric : str
        Target metric column name.
    covariate : str
        Pre-period covariate column name.
    alpha : float
        Two-sided significance level.

    Returns
    -------
    dict
        Raw vs CUPED standard error, variance reduction %, adjusted diff, CI, and p-value.
    """
    y = df[metric].to_numpy(dtype=float)
    x = df[covariate].to_numpy(dtype=float)

    var_x = float(np.var(x, ddof=1))
    theta = float(np.cov(y, x, ddof=1)[0, 1] / var_x) if var_x > 0 else 0.0
    y_cuped = y - theta * (x - np.mean(x))

    is_trt = (df["group"] == "treatment").to_numpy()
    y_ctrl_raw, y_trt_raw = y[~is_trt], y[is_trt]
    y_ctrl_adj, y_trt_adj = y_cuped[~is_trt], y_cuped[is_trt]

    se_raw = float(
        np.sqrt(np.var(y_trt_raw, ddof=1) / len(y_trt_raw) + np.var(y_ctrl_raw, ddof=1) / len(y_ctrl_raw))
    )
    se_adj = float(
        np.sqrt(np.var(y_trt_adj, ddof=1) / len(y_trt_adj) + np.var(y_ctrl_adj, ddof=1) / len(y_ctrl_adj))
    )

    var_raw = float(np.var(y, ddof=1))
    var_adj = float(np.var(y_cuped, ddof=1))
    variance_reduction_pct = float((1.0 - var_adj / var_raw) * 100.0) if var_raw > 0 else 0.0

    t_stat, p_value = stats.ttest_ind(y_trt_adj, y_ctrl_adj, equal_var=False)
    diff_adj = float(np.mean(y_trt_adj) - np.mean(y_ctrl_adj))
    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))

    return {
        "metric": metric,
        "covariate": covariate,
        "theta": theta,
        "variance_reduction_pct": variance_reduction_pct,
        "raw_se": se_raw,
        "cuped_se": se_adj,
        "diff_cuped": diff_adj,
        "ci_low": float(diff_adj - z_crit * se_adj),
        "ci_high": float(diff_adj + z_crit * se_adj),
        "t_stat": float(t_stat),
        "p_value": float(p_value),
        "significant": bool(p_value < alpha),
    }


def bunching_summary(df: pd.DataFrame, window: float = 20.0) -> pd.DataFrame:
    """Compute share of orders within `window` (default ₹20) above ₹149 and ₹199.

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame.
    window : float
        Width above each threshold in ₹ (default 20.0).

    Returns
    -------
    pd.DataFrame
        Summary table with shares in [149, 149+window] and [199, 199+window] per group.
    """
    orders = df[df["converted"] == 1].copy()
    rows = []
    for grp in ["control", "treatment"]:
        sub = orders[orders["group"] == grp]["cart_value"]
        n_orders = len(sub)
        share_149 = float(((sub >= 149.0) & (sub <= 149.0 + window)).mean()) if n_orders else 0.0
        share_199 = float(((sub >= 199.0) & (sub <= 199.0 + window)).mean()) if n_orders else 0.0
        rows.append(
            {
                "group": grp,
                "n_orders": int(n_orders),
                f"share_149_to_{int(149 + window)}": share_149,
                f"share_199_to_{int(199 + window)}": share_199,
            }
        )
    return pd.DataFrame(rows)


def segment_effects(
    df: pd.DataFrame,
    by: str = "city_tier",
    alpha: float = 0.05,
) -> pd.DataFrame:
    """Estimate conversion lift per segment with Benjamini-Hochberg FDR correction.

    Parameters
    ----------
    df : pd.DataFrame
        Experiment DataFrame.
    by : str
        Column name to segment by (e.g. 'city_tier', 'user_type', 'device').
    alpha : float
        Target FDR level.

    Returns
    -------
    pd.DataFrame
        Segment-level rates, lift, raw p-value, BH-adjusted p-value, and significance.
    """
    if by not in df.columns:
        raise ValueError(f"Column '{by}' not found in DataFrame.")

    records = []
    for seg_val, seg_df in df.groupby(by, sort=True):
        res = conversion_ztest(seg_df, alpha=alpha)
        records.append(
            {
                "segment": seg_val,
                "n_users": int(len(seg_df)),
                "control_rate": res["control_rate"],
                "treatment_rate": res["treatment_rate"],
                "lift": res["diff"],
                "ci_low": res["ci_low"],
                "ci_high": res["ci_high"],
                "p_value": res["p_value"],
            }
        )

    out = pd.DataFrame(records)
    if len(out) > 0:
        rejected, p_adj, _, _ = multipletests(out["p_value"], alpha=alpha, method="fdr_bh")
        out["p_adjusted_bh"] = p_adj
        out["significant_bh"] = rejected
    return out
