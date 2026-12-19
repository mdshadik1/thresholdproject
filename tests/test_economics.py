"""Unit tests for src/economics.py."""

import numpy as np
import pytest

from src.economics import annualized_impact, break_even_lift, decision, sensitivity_table
from src.simulator import simulate_experiment


def test_break_even_lift_exact_math() -> None:
    """Verify break-even conversion lift formula on hand-computed numbers.

    baseline_conv = 0.20, control_margin = ₹30, treatment_margin = ₹25:
    0.20 * 30 = 6.00 ₹/user.
    Required treatment_conv = 6.00 / 25 = 0.24 -> lift = +0.04 (+4 pp).
    """
    lift = break_even_lift(
        baseline_conv=0.20,
        control_margin_per_order=30.0,
        treatment_margin_per_order=25.0,
    )
    assert lift == pytest.approx(0.04, abs=1e-9)


def test_break_even_nonpositive_margin() -> None:
    """If treatment margin per order <= 0, break-even is impossible (inf)."""
    lift = break_even_lift(
        baseline_conv=0.15,
        control_margin_per_order=20.0,
        treatment_margin_per_order=0.0,
    )
    assert np.isinf(lift)


def test_decision_rules() -> None:
    """Verify SHIP, DON'T SHIP (SRM), and ITERATE (guardrail breached) branches."""
    conv_sig = {"control_rate": 0.15, "treatment_rate": 0.17, "diff": 0.02, "ci_low": 0.01, "ci_high": 0.03, "p_value": 0.001, "significant": True}
    srm_ok = {"srm_detected": False, "p_value": 0.8}
    srm_bad = {"srm_detected": True, "p_value": 1e-6, "control_share": 0.52, "treatment_share": 0.48}
    margin_ok = {"control_margin_per_order": 22.0, "treatment_margin_per_order": 21.5, "diff_per_order": -0.5, "ci_low": -1.2, "ci_high": 0.2, "guardrail_breached": False}
    margin_bad = {"control_margin_per_order": 22.0, "treatment_margin_per_order": 19.0, "diff_per_order": -3.0, "ci_low": -4.0, "ci_high": -2.0, "guardrail_breached": True}

    impact_pos = annualized_impact(conv_sig, margin_ok, annual_user_sessions=1_000_000)
    assert decision(conv_sig, margin_ok, srm_ok, impact_pos)["verdict"] == "SHIP"
    assert decision(conv_sig, margin_ok, srm_bad, impact_pos)["verdict"] == "DON'T SHIP"
    assert decision(conv_sig, margin_bad, srm_ok, impact_pos)["verdict"] == "ITERATE"


def test_sensitivity_table_shape() -> None:
    """Verify sensitivity_table returns expected dimensions."""
    df = simulate_experiment(n_users=4000, seed=7)
    tbl = sensitivity_table(df, delivery_costs=[30.0, 35.0], conv_lifts=[0.01, 0.02])
    assert tbl.shape == (2, 2)
