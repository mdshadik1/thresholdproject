"""Synthetic A/B experiment simulator for free-delivery threshold testing."""

from __future__ import annotations

import numpy as np
import pandas as pd

CONTROL_THRESHOLD = 199.0
TREATMENT_THRESHOLD = 149.0


def simulate_experiment(
    n_users: int = 50000,
    true_conv_lift: float = 0.015,
    bunching_strength: float = 0.6,
    srm_strength: float = 0.0,
    novelty_strength: float = 0.5,
    seed: int = 42,
    delivery_cost_per_free_order: float = 35.0,
    commission_rate: float = 0.22,
    n_days: int = 14,
) -> pd.DataFrame:
    """Simulate a user-level A/B test comparing ₹199 (control) vs ₹149 (treatment).

    Parameters
    ----------
    n_users : int
        Total number of users in the experiment.
    true_conv_lift : float
        Steady-state absolute conversion rate lift in treatment (e.g. 0.015 = +1.5 pp).
    bunching_strength : float
        Controls cart-value bunching above thresholds and basket shrink (0.0 to 1.0).
    srm_strength : float
        Controls sample ratio mismatch. 0.0 gives a 50/50 split; 1.0 gives ~51/49.
    novelty_strength : float
        Controls extra week-1 conversion lift in treatment that decays over time.
    seed : int
        Random seed for reproducibility.
    delivery_cost_per_free_order : float
        Platform subsidy (₹) when an order qualifies for free delivery.
    commission_rate : float
        Platform take rate on cart value (e.g. 0.22 = 22%).
    n_days : int
        Experiment duration in days.

    Returns
    -------
    pd.DataFrame
        User-level experiment table with conversion, cart value, and margin columns.
    """
    rng = np.random.default_rng(seed)

    # 1. Group assignment with optional Sample Ratio Mismatch (SRM)
    p_treatment = float(np.clip(0.5 - 0.01 * srm_strength, 0.05, 0.95))
    is_treatment = rng.random(n_users) < p_treatment
    group = np.where(is_treatment, "treatment", "control")

    # 2. User covariates
    user_id = np.arange(1, n_users + 1, dtype=np.int64)
    day = rng.integers(1, n_days + 1, size=n_users)

    city_tier = rng.choice(
        ["tier_1", "tier_2", "tier_3"],
        size=n_users,
        p=[0.45, 0.35, 0.20],
    )
    user_type = rng.choice(
        ["returning", "new"],
        size=n_users,
        p=[0.70, 0.30],
    )
    device = rng.choice(
        ["android", "ios", "web"],
        size=n_users,
        p=[0.72, 0.24, 0.04],
    )

    # Pre-period orders: strongly tied to user_type, used as CUPED covariate
    pre_lambda = np.where(user_type == "returning", 3.2, 0.4)
    pre_period_orders = rng.poisson(lam=pre_lambda)

    # 3. Conversion probability with covariate effects and novelty decay
    tier_conv_adj = np.where(
        city_tier == "tier_1", 0.02, np.where(city_tier == "tier_2", 0.00, -0.02)
    )
    type_conv_adj = np.where(user_type == "returning", 0.04, -0.03)
    pre_conv_adj = 0.012 * np.minimum(pre_period_orders, 8)

    base_conv_prob = 0.11 + tier_conv_adj + type_conv_adj + pre_conv_adj

    # Novelty effect: extra lift in early days that decays exponentially
    novelty_boost = novelty_strength * 0.020 * np.exp(-(day - 1) / 4.0)
    conv_prob = np.where(
        is_treatment,
        base_conv_prob + true_conv_lift + novelty_boost,
        base_conv_prob,
    )
    conv_prob = np.clip(conv_prob, 0.01, 0.95)
    converted = (rng.random(n_users) < conv_prob).astype(np.int64)

    # 4. Right-skewed lognormal cart value by city tier (for converted users)
    mu_map = np.where(
        city_tier == "tier_1",
        np.log(245.0),
        np.where(city_tier == "tier_2", np.log(205.0), np.log(175.0)),
    )
    sigma_map = np.where(
        city_tier == "tier_1", 0.42, np.where(city_tier == "tier_2", 0.40, 0.38)
    )
    # Slight correlation with pre_period_orders for realistic CUPED signal
    mu_adjusted = mu_map + 0.015 * np.minimum(pre_period_orders, 8)
    raw_cart = rng.lognormal(mean=mu_adjusted, sigma=sigma_map)
    raw_cart = np.maximum(raw_cart, 60.0)

    # 5. Cart-bunching and basket shrink
    cart_value = raw_cart.copy()
    b_strength = float(np.clip(bunching_strength, 0.0, 1.0))

    if b_strength > 0.0:
        # Control: carts just below 199 (160..199) bunch just above 199 (199..219)
        ctrl_near = (~is_treatment) & (raw_cart >= 160.0) & (raw_cart < CONTROL_THRESHOLD)
        ctrl_bump = ctrl_near & (rng.random(n_users) < 0.65 * b_strength)
        cart_value[ctrl_bump] = rng.uniform(
            CONTROL_THRESHOLD, CONTROL_THRESHOLD + 20.0, size=int(ctrl_bump.sum())
        )

        # Treatment: carts just below 149 (115..149) bunch just above 149 (149..169)
        trt_near = is_treatment & (raw_cart >= 115.0) & (raw_cart < TREATMENT_THRESHOLD)
        trt_bump = trt_near & (rng.random(n_users) < 0.65 * b_strength)
        cart_value[trt_bump] = rng.uniform(
            TREATMENT_THRESHOLD, TREATMENT_THRESHOLD + 20.0, size=int(trt_bump.sum())
        )

        # Treatment basket shrink: carts in 199..225 shrink down to 149..169
        trt_shrink_cand = is_treatment & (raw_cart >= CONTROL_THRESHOLD) & (raw_cart <= 225.0)
        trt_shrink = trt_shrink_cand & (rng.random(n_users) < 0.35 * b_strength)
        cart_value[trt_shrink] = rng.uniform(
            TREATMENT_THRESHOLD, TREATMENT_THRESHOLD + 20.0, size=int(trt_shrink.sum())
        )

    cart_value = np.round(np.where(converted == 1, cart_value, 0.0), 2)

    # 6. Delivery cost, discounts, and contribution margin
    threshold = np.where(is_treatment, TREATMENT_THRESHOLD, CONTROL_THRESHOLD)
    qualifies_free = (converted == 1) & (cart_value >= threshold)
    delivery_cost = np.where(qualifies_free, delivery_cost_per_free_order, 0.0)

    # Promotional discounts: higher for new users
    discount_rate = np.where(
        user_type == "new",
        rng.uniform(0.03, 0.08, size=n_users),
        rng.uniform(0.00, 0.04, size=n_users),
    )
    discount = np.round(np.where(converted == 1, cart_value * discount_rate, 0.0), 2)

    margin = np.round(
        np.where(
            converted == 1,
            cart_value * commission_rate - delivery_cost - discount,
            0.0,
        ),
        2,
    )

    return pd.DataFrame(
        {
            "user_id": user_id,
            "group": group,
            "day": day,
            "city_tier": city_tier,
            "user_type": user_type,
            "device": device,
            "converted": converted,
            "cart_value": cart_value,
            "delivery_cost": delivery_cost,
            "discount": discount,
            "margin": margin,
            "pre_period_orders": pre_period_orders,
        }
    )
