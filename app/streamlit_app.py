"""Interactive Streamlit dashboard for ThresholdLab A/B experimentation."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.economics import annualized_impact, break_even_lift, decision, sensitivity_table
from src.simulator import simulate_experiment
from src.stats_engine import (
    aov_test,
    bunching_summary,
    conversion_ztest,
    cuped_adjust,
    margin_test,
    segment_effects,
    srm_check,
)

st.set_page_config(page_title="ThresholdLab — Free Delivery A/B Platform", layout="wide")
st.title("ThresholdLab: Free-Delivery Threshold Experiment (₹199 vs ₹149)")
st.caption("Synthetic experimentation platform for conversion, basket bunching, and unit economics.")

with st.sidebar:
    st.header("Experiment Parameters")
    n_users = st.slider("Sample Size (users)", min_value=10000, max_value=100000, value=50000, step=5000)
    true_lift_pp = st.slider("True Conversion Lift (pp)", min_value=0.0, max_value=4.0, value=1.5, step=0.25)
    bunching_strength = st.slider("Bunching & Shrink Strength", min_value=0.0, max_value=1.0, value=0.6, step=0.1)
    srm_strength = st.slider("SRM Strength (0 = clean)", min_value=0.0, max_value=2.0, value=0.0, step=0.25)
    novelty_strength = st.slider("Novelty Effect Strength", min_value=0.0, max_value=1.0, value=0.5, step=0.1)
    delivery_cost = st.slider("Delivery Cost per Free Order (₹)", min_value=20.0, max_value=50.0, value=35.0, step=1.0)
    seed = st.number_input("Random Seed", min_value=1, max_value=99999, value=42, step=1)

df = simulate_experiment(
    n_users=int(n_users),
    true_conv_lift=true_lift_pp / 100.0,
    bunching_strength=float(bunching_strength),
    srm_strength=float(srm_strength),
    novelty_strength=float(novelty_strength),
    seed=int(seed),
    delivery_cost_per_free_order=float(delivery_cost),
)

n_ctrl = int((df["group"] == "control").sum())
n_trt = int((df["group"] == "treatment").sum())
srm_res = srm_check(n_ctrl, n_trt)
conv_res = conversion_ztest(df)
aov_res = aov_test(df)
margin_res = margin_test(df)
cuped_res = cuped_adjust(df, metric="converted", covariate="pre_period_orders")
impact_res = annualized_impact(conv_res, margin_res)
verdict_res = decision(conv_res, margin_res, srm_res, impact_res)

# 1. SRM Check
if srm_res["srm_detected"]:
    st.error(
        f"SRM DETECTED (p = {srm_res['p_value']:.2e}): Control {srm_res['control_share']:.2%} "
        f"({n_ctrl:,}) vs Treatment {srm_res['treatment_share']:.2%} ({n_trt:,})."
    )
else:
    st.success(
        f"SRM Check Passed (p = {srm_res['p_value']:.3f}): Control {srm_res['control_share']:.2%} "
        f"({n_ctrl:,}) vs Treatment {srm_res['treatment_share']:.2%} ({n_trt:,})."
    )

# 2. Primary & Guardrail Metrics
col1, col2, col3, col4 = st.columns(4)
col1.metric(
    "Conversion Rate (Treatment vs Control)",
    f"{conv_res['treatment_rate']:.2%}",
    f"{conv_res['diff']*100:+.2f} pp (95% CI [{conv_res['ci_low']*100:+.2f}, {conv_res['ci_high']*100:+.2f}])",
)
col2.metric(
    "AOV (Orders)",
    f"₹{aov_res['treatment_mean']:.1f}",
    f"₹{aov_res['diff']:+.1f} (95% CI [₹{aov_res['ci_low']:+.1f}, ₹{aov_res['ci_high']:+.1f}])",
)
col3.metric(
    "Margin / Order (Guardrail)",
    f"₹{margin_res['treatment_margin_per_order']:.2f}",
    f"₹{margin_res['diff_per_order']:+.2f} (95% CI [₹{margin_res['ci_low']:+.2f}, ₹{margin_res['ci_high']:+.2f}])",
)
col4.metric(
    "CUPED Variance Reduction",
    f"{cuped_res['variance_reduction_pct']:.1f}%",
    f"SE: {cuped_res['raw_se']:.5f} -> {cuped_res['cuped_se']:.5f}",
)

# 3. Charts: Cart Value Histogram & Break-Even Curve
left_col, right_col = st.columns(2)

with left_col:
    st.subheader("Cart-Value Distribution & Threshold Bunching")
    orders = df[df["converted"] == 1]
    ctrl_carts = orders[orders["group"] == "control"]["cart_value"]
    trt_carts = orders[orders["group"] == "treatment"]["cart_value"]

    fig1, ax1 = plt.subplots(figsize=(6.5, 4.2))
    bins = np.linspace(80, 450, 45)
    ax1.hist(ctrl_carts, bins=bins, density=True, alpha=0.55, color="#4C78A8", label="Control (₹199)")
    ax1.hist(trt_carts, bins=bins, density=True, alpha=0.55, color="#F58518", label="Treatment (₹149)")
    ax1.axvline(149, color="#F58518", linestyle="--", linewidth=1.8, label="₹149 Threshold")
    ax1.axvline(199, color="#4C78A8", linestyle="--", linewidth=1.8, label="₹199 Threshold")
    ax1.set_xlabel("Cart Value (₹)")
    ax1.set_ylabel("Density")
    ax1.legend(fontsize=8)
    fig1.tight_layout()
    st.pyplot(fig1)

with right_col:
    st.subheader("Break-Even Conversion Lift Analysis")
    be_lift = break_even_lift(
        conv_res["control_rate"],
        margin_res["control_margin_per_order"],
        margin_res["treatment_margin_per_order"],
    )
    lifts = np.linspace(0.0, 0.045, 50)
    annual_deltas = [
        ((conv_res["control_rate"] + l) * margin_res["treatment_margin_per_order"]
         - conv_res["control_rate"] * margin_res["control_margin_per_order"]) * 12.0
        for l in lifts
    ]

    fig2, ax2 = plt.subplots(figsize=(6.5, 4.2))
    ax2.plot(lifts * 100, annual_deltas, color="#4C78A8", linewidth=2, label="Annual Margin Delta (₹M)")
    ax2.axhline(0, color="#222222", linestyle="--", linewidth=1)
    if np.isfinite(be_lift):
        ax2.axvline(be_lift * 100, color="#E45756", linestyle=":", linewidth=1.8, label=f"Break-even: +{be_lift*100:.2f} pp")
    ax2.axvline(conv_res["diff"] * 100, color="#54A24B", linestyle="-.", linewidth=1.8, label=f"Observed: +{conv_res['diff']*100:.2f} pp")
    ax2.set_xlabel("Absolute Conversion Lift (pp)")
    ax2.set_ylabel("Annualized Impact (₹ Millions)")
    ax2.legend(fontsize=8)
    fig2.tight_layout()
    st.pyplot(fig2)

# 4. Final Verdict Box
st.subheader("Final Decision & Annualized ₹ Impact")
verdict_text = (
    f"**Verdict: {verdict_res['verdict']}**\n\n"
    f"{verdict_res['reason']}\n\n"
    f"- **Base Case**: ₹{impact_res['base_inr']/1e6:+.2f}M / yr | "
    f"**Best Case**: ₹{impact_res['best_inr']/1e6:+.2f}M / yr | "
    f"**Worst Case**: ₹{impact_res['worst_inr']/1e6:+.2f}M / yr"
)
if verdict_res["verdict"] == "SHIP":
    st.success(verdict_text)
elif verdict_res["verdict"] == "DON'T SHIP":
    st.error(verdict_text)
else:
    st.warning(verdict_text)

with st.expander("Diagnostics: Bunching, Segment Effects & Sensitivity Table"):
    st.write("**Cart Bunching Summary (within ₹20 above threshold)**")
    st.dataframe(bunching_summary(df), use_container_width=True)
    st.write("**Segment Effects by City Tier (Benjamini-Hochberg adjusted)**")
    st.dataframe(segment_effects(df, by="city_tier"), use_container_width=True)
    st.write("**Annualized ₹ Impact Sensitivity (Delivery Cost vs. Conversion Lift)**")
    st.dataframe(sensitivity_table(df), use_container_width=True)
