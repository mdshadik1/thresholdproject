"""Unit tests for src/stats_engine.py."""

import numpy as np
import pandas as pd
import pytest

from src.simulator import simulate_experiment
from src.stats_engine import (
    aov_test,
    bunching_summary,
    conversion_ztest,
    cuped_adjust,
    sample_size_two_proportions,
    segment_effects,
    srm_check,
)


def test_sample_size_textbook_value() -> None:
    """Verify sample_size_two_proportions against a known textbook calculation.

    For baseline p1 = 0.10, mde = 0.02 (p2 = 0.12), alpha = 0.05, power = 0.80:
    Standard normal formula gives ~3,836–3,843 per group depending on pooled/unpooled H0.
    """
    n = sample_size_two_proportions(baseline=0.10, mde=0.02, alpha=0.05, power=0.80)
    assert 3800 <= n <= 3900


def test_srm_detection_unbalanced() -> None:
    """Obviously unbalanced traffic (55/45 on 10,000 users) must trigger SRM."""
    res = srm_check(n_control=5500, n_treatment=4500, expected_ratio=0.5)
    assert res["srm_detected"] is True
    assert res["p_value"] < 1e-6


def test_srm_clean_balanced() -> None:
    """Clean 50/50 traffic should not trigger SRM."""
    res = srm_check(n_control=5010, n_treatment=4990, expected_ratio=0.5)
    assert res["srm_detected"] is False
    assert res["p_value"] > 0.5


def test_conversion_ztest_hand_computed() -> None:
    """Verify conversion_ztest on a hand-computed 2-proportion dataset.

    Control: 100 / 1000 = 0.10
    Treatment: 150 / 1000 = 0.15
    Pooled p = 250 / 2000 = 0.125
    SE_pooled = sqrt(0.125 * 0.875 * (1/1000 + 1/1000)) = 0.014790199...
    z = (0.15 - 0.10) / 0.014790199 = 3.380617...
    """
    df = pd.DataFrame(
        {
            "group": ["control"] * 1000 + ["treatment"] * 1000,
            "converted": [1] * 100 + [0] * 900 + [1] * 150 + [0] * 850,
        }
    )
    res = conversion_ztest(df)
    assert res["control_rate"] == pytest.approx(0.10, abs=1e-9)
    assert res["treatment_rate"] == pytest.approx(0.15, abs=1e-9)
    assert res["diff"] == pytest.approx(0.05, abs=1e-9)
    assert res["z_stat"] == pytest.approx(3.380617, abs=1e-4)
    assert res["significant"] is True
    assert res["ci_low"] < 0.05 < res["ci_high"]


def test_cuped_and_bunching_and_segments() -> None:
    """Smoke test CUPED variance reduction, bunching shift, and BH segment correction."""
    df = simulate_experiment(n_users=10000, true_conv_lift=0.02, bunching_strength=0.8, seed=42)
    cuped = cuped_adjust(df, metric="converted", covariate="pre_period_orders")
    assert cuped["variance_reduction_pct"] > 0.0
    assert cuped["cuped_se"] < cuped["raw_se"]

    bunch = bunching_summary(df)
    ctrl_row = bunch[bunch["group"] == "control"].iloc[0]
    trt_row = bunch[bunch["group"] == "treatment"].iloc[0]
    assert trt_row["share_149_to_169"] > ctrl_row["share_149_to_169"]
    assert ctrl_row["share_199_to_219"] > trt_row["share_199_to_219"]

    seg = segment_effects(df, by="city_tier")
    assert len(seg) == 3
    assert "p_adjusted_bh" in seg.columns

    aov = aov_test(df)
    assert aov["welch_p_value"] >= 0.0
    assert aov["mann_whitney_p_value"] >= 0.0
