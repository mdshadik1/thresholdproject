"""Unit economics, break-even lift, sensitivity analysis, and ship decision."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def break_even_lift(
    baseline_conv: float,
    control_margin_per_order: float,
    treatment_margin_per_order: float,
) -> float:
    """Compute minimum absolute conversion lift needed to keep margin per user flat.

    At break-even:
        (baseline_conv + lift) * treatment_margin_per_order = baseline_conv * control_margin_per_order

    Parameters
    ----------
    baseline_conv : float
        Control conversion rate (orders per user).
    control_margin_per_order : float
        Average contribution margin per order in control (₹).
    treatment_margin_per_order : float
        Average contribution margin per order in treatment (₹).

    Returns
    -------
    float
        Required absolute conversion lift (in probability units, e.g. 0.02 = +2 pp).
        Returns `np.inf` if treatment margin per order is <= 0.
    """
    if treatment_margin_per_order <= 0:
        return float("inf")
    required_conv = baseline_conv * (control_margin_per_order / treatment_margin_per_order)
    return float(required_conv - baseline_conv)


def annualized_impact(
    conv_res: dict[str, Any],
    margin_res: dict[str, Any],
    annual_user_sessions: int = 12_000_000,
) -> dict[str, float]:
    """Estimate annualized ₹ contribution margin impact (base, best, worst cases).

    Uses the conversion lift 95% CI combined with margin per order CI to bound
    worst, base, and best annual ₹ outcomes.
    """
    p_ctrl = conv_res["control_rate"]
    m_ctrl = margin_res["control_margin_per_order"]
    m_trt = margin_res["treatment_margin_per_order"]

    base_diff_per_user = (conv_res["treatment_rate"] * m_trt) - (p_ctrl * m_ctrl)

    # Worst case: lower bound conversion lift and lower bound treatment margin
    p_trt_low = max(0.0, p_ctrl + conv_res["ci_low"])
    m_trt_low = m_ctrl + margin_res["ci_low"]
    worst_diff_per_user = (p_trt_low * m_trt_low) - (p_ctrl * m_ctrl)

    # Best case: upper bound conversion lift and upper bound treatment margin
    p_trt_high = min(1.0, p_ctrl + conv_res["ci_high"])
    m_trt_high = m_ctrl + margin_res["ci_high"]
    best_diff_per_user = (p_trt_high * m_trt_high) - (p_ctrl * m_ctrl)

    return {
        "annual_user_sessions": float(annual_user_sessions),
        "base_inr": float(base_diff_per_user * annual_user_sessions),
        "best_inr": float(best_diff_per_user * annual_user_sessions),
        "worst_inr": float(worst_diff_per_user * annual_user_sessions),
        "margin_per_user_delta": float(base_diff_per_user),
    }


def sensitivity_table(
    df: pd.DataFrame,
    delivery_costs: list[float] | None = None,
    conv_lifts: list[float] | None = None,
    commission_rate: float = 0.22,
    annual_user_sessions: int = 12_000_000,
) -> pd.DataFrame:
    """Build a sensitivity matrix of annual ₹ margin impact across delivery costs and lifts.

    Rows correspond to `delivery_costs` (₹ per free order); columns correspond to
    absolute conversion lifts (e.g. +0.5 pp to +3.0 pp).
    """
    if delivery_costs is None:
        delivery_costs = [25.0, 30.0, 35.0, 40.0, 45.0]
    if conv_lifts is None:
        conv_lifts = [0.005, 0.010, 0.015, 0.020, 0.025, 0.030]

    ctrl = df[df["group"] == "control"]
    trt = df[df["group"] == "treatment"]
    p_ctrl = float(ctrl["converted"].mean())

    ctrl_orders = ctrl[ctrl["converted"] == 1]
    trt_orders = trt[trt["converted"] == 1]

    ctrl_free = (ctrl_orders["cart_value"] >= 199.0).to_numpy(dtype=float)
    trt_free = (trt_orders["cart_value"] >= 149.0).to_numpy(dtype=float)

    ctrl_rev_less_disc = (
        ctrl_orders["cart_value"] * commission_rate - ctrl_orders["discount"]
    ).to_numpy(dtype=float)
    trt_rev_less_disc = (
        trt_orders["cart_value"] * commission_rate - trt_orders["discount"]
    ).to_numpy(dtype=float)

    matrix: dict[str, list[float]] = {}
    for lift in conv_lifts:
        col_label = f"+{lift * 100:.1f} pp"
        col_vals = []
        for dc in delivery_costs:
            m_ctrl = float(np.mean(ctrl_rev_less_disc - ctrl_free * dc))
            m_trt = float(np.mean(trt_rev_less_disc - trt_free * dc))
            delta_per_user = ((p_ctrl + lift) * m_trt) - (p_ctrl * m_ctrl)
            col_vals.append(round(delta_per_user * annual_user_sessions, 0))
        matrix[col_label] = col_vals

    out = pd.DataFrame(matrix, index=[f"₹{dc:.0f}" for dc in delivery_costs])
    out.index.name = "delivery_cost"
    return out


def decision(
    conv_res: dict[str, Any],
    margin_res: dict[str, Any],
    srm_res: dict[str, Any],
    impact_res: dict[str, float],
) -> dict[str, Any]:
    """Return SHIP / DON'T SHIP / ITERATE recommendation with structured reasoning."""
    if srm_res["srm_detected"]:
        return {
            "verdict": "DON'T SHIP",
            "reason": (
                f"Sample Ratio Mismatch detected (p={srm_res['p_value']:.2e}, "
                f"split {srm_res['control_share']:.2%}/{srm_res['treatment_share']:.2%}). "
                "Experiment telemetry is compromised; fix randomization before trusting lift."
            ),
        }

    conv_sig_pos = conv_res["significant"] and (conv_res["diff"] > 0)
    guardrail_breached = margin_res["guardrail_breached"]
    base_inr = impact_res["base_inr"]

    if conv_sig_pos and not guardrail_breached and base_inr > 0:
        return {
            "verdict": "SHIP",
            "reason": (
                f"Conversion rose by +{conv_res['diff']*100:.2f} pp (p={conv_res['p_value']:.2e}) "
                f"without breaching the margin guardrail, yielding an estimated "
                f"₹{base_inr/1e6:+.2f}M annualized impact."
            ),
        }

    if conv_sig_pos and guardrail_breached and base_inr > 0:
        return {
            "verdict": "ITERATE",
            "reason": (
                f"Conversion rose significantly (+{conv_res['diff']*100:.2f} pp), and net annual "
                f"margin is positive (₹{base_inr/1e6:+.2f}M), but per-order margin fell by "
                f"₹{abs(margin_res['diff_per_order']):.2f} (guardrail breached). "
                "Consider a ₹169 or tier-specific threshold."
            ),
        }

    if conv_sig_pos and base_inr <= 0:
        return {
            "verdict": "DON'T SHIP",
            "reason": (
                f"Conversion rose (+{conv_res['diff']*100:.2f} pp), but basket shrink and "
                f"free-delivery subsidies reduce net annualized margin by ₹{abs(base_inr)/1e6:.2f}M."
            ),
        }

    return {
        "verdict": "ITERATE",
        "reason": (
            f"Conversion lift (+{conv_res['diff']*100:.2f} pp, p={conv_res['p_value']:.3f}) is "
            "not statistically significant. Extend test duration or target high-elasticity segments."
        ),
    }
