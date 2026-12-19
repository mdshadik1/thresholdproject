# Decision Memo: Free-Delivery Threshold Reduction (₹199 -> ₹149)

**Verdict: DON'T SHIP**  
**Estimated Annualized Impact:** **-₹10.93M / year** (95% range: **-₹13.99M** worst case to **-₹7.74M** best case, at 12M annual user-sessions)

---

## 1. Executive Summary
Lowering the free-delivery threshold from **₹199** (Control) to **₹149** (Treatment) in a 50,000-user simulated experiment (`seed=42`) successfully increased order conversion by **+1.57 pp** (`16.34%` -> `17.92%`, `p = 2.96e-06`), but **breached the contribution margin guardrail**. Basket shrink and additional ₹35 free-delivery subsidies reduced margin per order by **-₹7.24** (`₹24.55` -> `₹17.31`, `p = 8.45e-67`). To break even on contribution margin, the treatment would need a **+6.84 pp** conversion lift—more than 4x the observed lift.

## 2. Key Experiment Results
| Metric | Control (₹199) | Treatment (₹149) | Delta / Lift | Statistical Evidence |
| --- | --- | --- | --- | --- |
| Sample Split | 25,186 (50.37%) | 24,814 (49.63%) | — | SRM Check Passed (`p = 0.096`) |
| Conversion Rate | 16.34% | 17.92% | **+1.57 pp** (+9.64% rel) | `z = 4.67`, `p = 2.96e-06`, 95% CI `[+0.91, +2.24] pp` |
| AOV (Converted) | ₹254.67 | ₹246.89 | **-₹7.77** | Welch `p = 0.0015`, Mann-Whitney `p = 3.05e-06` |
| Margin / Order (Guardrail) | ₹24.55 | ₹17.31 | **-₹7.24** | `t = -17.42`, `p = 8.45e-67` (**Guardrail Breached**) |
| Margin / User | ₹4.01 | ₹3.10 | **-₹0.91** | **-₹10.93M / yr** annualized |
| Bunching (`₹149–₹169` / `₹199–₹219`) | 6.71% / 15.38% | 16.13% / 7.35% | Clear downward shift | Customers shrunk ₹199+ baskets to ₹149+ |

## 3. Risks & Limitations
- **Novelty Decay**: Treatment lift is front-loaded in Week 1 and decays over the 14-day window; steady-state lift is likely lower than the 14-day average.
- **Rider-Supply Interference**: Higher order volume at lower ticket sizes can strain fleet utilization and increase delivery cost per order during peak hours.
- **Short Test Duration & Habit Formation**: 14 days does not capture long-term retention or repeat-order frequency gains.

## 4. Recommended Next Steps
1. **Do not ship ₹149 globally.**
2. **Test an intermediate threshold (₹169 or ₹179)** or **segment-targeted free delivery** (e.g., `tier_1` cities where base AOV is ₹245+ and margin cushion is larger, or new-user acquisition cohorts).
3. **Run a 4–6 week long-term holdout** on any follow-up threshold test to measure true retention vs. novelty decay.
