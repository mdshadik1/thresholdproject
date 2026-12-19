# ThresholdLab Simulation & Economics Assumptions

All data in ThresholdLab is synthetically generated using `src/simulator.py` with fixed random seeds (`seed=42` by default). Below are the exact quantitative assumptions used across the simulator and unit economics model.

## 1. Experiment Design & Traffic
- **Control**: Free delivery on orders with `cart_value >= ₹199`.
- **Treatment**: Free delivery on orders with `cart_value >= ₹149`.
- **Default sample size**: `50,000` users over `14` days (`day` 1 to 14, uniform).
- **Randomization**: Intended 50/50 split (`p_treatment = 0.50` when `srm_strength = 0.0`).
- **Sample Ratio Mismatch (SRM)**: `p_treatment = 0.50 - 0.01 * srm_strength`, producing an approximate `51% / 49%` split at `srm_strength = 1.0`.

## 2. User Mix & Pre-Period Covariates
- **City Tier**: `tier_1` (45%), `tier_2` (35%), `tier_3` (20%).
- **User Type**: `returning` (70%), `new` (30%).
- **Device**: `android` (72%), `ios` (24%), `web` (4%).
- **Pre-period orders**: Poisson distributed with `lambda = 3.2` for returning users and `lambda = 0.4` for new users.

## 3. Conversion & Novelty Effect
- **Baseline conversion rate**: Base `11%` + city tier adjustment (`+2 pp` tier 1, `0 pp` tier 2, `-2 pp` tier 3) + user type adjustment (`+4 pp` returning, `-3 pp` new) + `1.2 pp * min(pre_period_orders, 8)`. Overall control conversion averages ~`16%–17%`.
- **True steady-state lift**: Default `+1.5 pp` (`0.015` absolute lift).
- **Novelty decay**: Extra treatment lift on day `t` is `novelty_strength * 0.020 * exp(-(t - 1) / 4.0)`. At `novelty_strength = 0.5`, day 1 gets `+1.0 pp` extra lift, decaying to `+0.22 pp` by day 7 and `+0.04 pp` by day 14.

## 4. Cart Value (AOV) & Bunching
- **Base distribution**: Lognormal (`sigma = 0.42 / 0.40 / 0.38` for tier 1 / 2 / 3), with median cart values of `₹245` (tier 1), `₹205` (tier 2), and `₹175` (tier 3), plus `+1.5%` per `min(pre_period_orders, 8)`. Floor at `₹60`.
- **Control bunching (`₹199`)**: `65% * bunching_strength` of carts in `[₹160, ₹199)` shift to `Uniform(₹199, ₹219)`.
- **Treatment bunching (`₹149`)**: `65% * bunching_strength` of carts in `[₹115, ₹149)` shift to `Uniform(₹149, ₹169)`.
- **Basket shrink**: `35% * bunching_strength` of treatment carts in `[₹199, ₹225]` shrink to `Uniform(₹149, ₹169)`.

## 5. Unit Economics & Margin
- **Platform commission rate**: `22%` (`0.22`) of `cart_value`.
- **Free delivery subsidy (`delivery_cost`)**: `₹35.00` per order when `cart_value >= threshold`; `₹0.00` when `cart_value < threshold` (customer-paid delivery fee covers rider cost).
- **Promotional discounts**: `Uniform(3%, 8%)` of `cart_value` for new users; `Uniform(0%, 4%)` for returning users.
- **Contribution margin per order**: `cart_value * 0.22 - delivery_cost - discount`.
- **Annualization scale**: Default `1,000,000` monthly active users (`12,000,000` annual user-sessions) unless overridden.
