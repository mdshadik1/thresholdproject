# ThresholdLab — Free-Delivery Threshold Experimentation Platform (₹199 vs ₹149)

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B.svg)
![Tests](https://img.shields.io/badge/pytest-9%20passed-brightgreen.svg)

> **Business Decision: DON'T SHIP**  
> Lowering the free-delivery threshold from **₹199** (Control) to **₹149** (Treatment) raises conversion by **+1.57 pp** (`16.34%` → `17.92%`, `p = 2.96e-06`), but **reduces contribution margin by -₹7.24 per order** (`₹24.55` → `₹17.31`, `p = 8.45e-67`). At 12M annual user-sessions, this projects a **-₹10.93M annual loss**—breaking even requires a **+6.84 pp** conversion lift.

> **Synthetic Data Notice:** All data in this repository is **synthetically generated** on the fly by [`src/simulator.py`](src/simulator.py) (`seed=42`). No proprietary or external dataset is used.

---

## Live Streamlit App

- **Local Dashboard:** `http://localhost:8501` (after running `streamlit run app/streamlit_app.py`)
- **Streamlit Community Cloud (after deployment):** [`https://thresholdlab.streamlit.app`](https://thresholdlab.streamlit.app) *(deploy `thresholdlab/app/streamlit_app.py` on [share.streamlit.io](https://share.streamlit.io) and update this URL if your app slug differs)*

---

## Project Metrics

| Category | Metric | Formula / Test | Baseline Result (`seed=42`) |
| --- | --- | --- | --- |
| **Data Quality** | Sample Ratio Mismatch (SRM) | Chi-square goodness-of-fit (`50/50`) | `p = 0.096` (Passed) |
| **Primary Metric 1** | Conversion Rate (Orders / User) | Two-proportion z-test + 95% Wald CI | `16.34%` → `17.92%` (**+1.57 pp**, `p = 2.96e-06`) |
| **Primary Metric 2** | Average Order Value (AOV) | Welch t-test + Mann-Whitney U | `₹254.67` → `₹246.89` (**-₹7.77**, `p = 0.0015`) |
| **Guardrail Metric** | Contribution Margin / Order | `cart_value * 0.22 - delivery_cost - discount` | `₹24.55` → `₹17.31` (**-₹7.24**, `p = 8.45e-67`, Breached) |
| **Variance Reduction** | CUPED Adjusted Conversion | `Y - theta * (X - mean(X))` (`pre_period_orders`) | `1.17%` variance reduction |
| **Behavioral Diagnostic** | Cart Bunching (`+₹20` window) | Share in `[₹149, ₹169]` vs `[₹199, ₹219]` | Control `6.71% / 15.38%` → Treatment `16.13% / 7.35%` |
| **Economic Break-Even** | Break-Even Conversion Lift | Lift needed for flat margin per user | **+6.84 pp** required (vs `+1.57 pp` observed) |
| **Net P&L Impact** | Annualized Contribution Margin | 12M annual user-sessions (base / best / worst) | **-₹10.93M / yr** (`-₹7.74M` to `-₹13.99M`) |

---

## Key Results Summary (`n = 50,000`, `seed = 42`)

| Metric | Control (₹199) | Treatment (₹149) | Delta / Lift | Result |
| --- | --- | --- | --- | --- |
| **Traffic Split (SRM Check)** | 25,186 (50.37%) | 24,814 (49.63%) | — | Passed (`p = 0.096`) |
| **Conversion Rate** | 16.34% | 17.92% | **+1.57 pp** (+9.64% rel) | Significant (`p = 2.96e-06`) |
| **Average Order Value (AOV)** | ₹254.67 | ₹246.89 | **-₹7.77** | Significant (`p = 0.0015`) |
| **Margin / Order (Guardrail)** | ₹24.55 | ₹17.31 | **-₹7.24** | **Guardrail Breached** (`p = 8.45e-67`) |
| **Annualized Margin Impact** | — | — | **-₹10.93M / yr** | Range: `-₹13.99M` to `-₹7.74M` |

---

## Visual Overview & Validation Charts

### 1. Cart Bunching & Break-Even Analysis
![Cart Bunching and Break-Even Analysis](docs/charts/experiment_overview.png)

### 2. Statistical Self-Validation (`python -m src.validation`)
| Type I Error Calibration (FPR = 0.045) | Empirical Power vs. Target (0.780 vs 0.800) |
| :---: | :---: |
| ![Type I Error Validation](docs/charts/type1_error_validation.png) | ![Power Validation](docs/charts/power_validation.png) |

### 3. Daily Peeking Inflation vs. O'Brien-Fleming Alpha Spending
![Peeking vs O'Brien-Fleming](docs/charts/peeking_vs_obf.png)

---

## Quickstart

```bash
cd thresholdlab
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Run unit tests (9 tests)
pytest

# 2. Run Monte Carlo validation & regenerate charts
python -m src.validation

# 3. Launch the interactive Streamlit dashboard
streamlit run app/streamlit_app.py
```

---

## Simulation Assumptions

Full quantitative assumptions are documented in [`docs/assumptions.md`](docs/assumptions.md):
- **Traffic**: 50,000 users over 14 days, 50/50 split (with configurable SRM).
- **AOV**: Right-skewed lognormal by city tier (medians: ₹245 Tier 1, ₹205 Tier 2, ₹175 Tier 3).
- **Cart Bunching & Basket Shrink**: Control orders cluster above ₹199 (`15.38%` in `₹199–₹219`); treatment shifts clustering to `₹149–₹169` (`16.13%`) and shrinks baskets from the ₹199–₹225 range.
- **Unit Economics**: `margin = cart_value * 0.22 - delivery_cost_if_free (₹35) - discount`.

---

## Limitations & Proposed Follow-Up

1. **Novelty Effect**: Week-1 treatment lift is inflated by novelty and decays exponentially over the 14-day window; steady-state lift is lower.
2. **Rider-Supply Interference (SUTVA)**: In a live marketplace, higher order volume competes for the same rider pool, potentially increasing delivery times and fulfillment costs.
3. **Short Test Duration**: A 14-day window misses multi-week repeat-order frequency and customer habit formation.
4. **Long-Term Holdout**: Future tests (e.g., an intermediate **₹169** threshold or **Tier-1-only ₹149**) should retain a **5–10% long-term holdout** for 60–90 days to measure net LTV.

---

## Project Structure

```text
thresholdlab/
├── app/streamlit_app.py        # Interactive Streamlit dashboard
├── docs/
│   ├── assumptions.md          # Quantitative simulator & economics assumptions
│   ├── decision_memo.md        # One-page executive ship/no-ship memo
│   ├── phase_notes.md          # Plain-English guide to every function
│   ├── PROGRESS.md             # Phase-by-phase completion checklist
│   └── charts/                 # Validation & overview PNGs for GitHub/README
├── notebooks/analysis.ipynb    # End-to-end walkthrough notebook
├── src/
│   ├── simulator.py            # Synthetic A/B experiment generator
│   ├── stats_engine.py         # Sample size, SRM, z-test, Welch/MWU, CUPED, BH
│   ├── validation.py           # Monte Carlo Type I error, power, peeking/OBF
│   └── economics.py            # Break-even lift, annualized ₹ impact, verdict
├── tests/
│   ├── test_stats.py           # Statistical engine unit tests
│   └── test_economics.py       # Unit economics & decision rule tests
├── pyproject.toml              # Pytest configuration
└── requirements.txt            # Python dependencies
```
