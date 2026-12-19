# ThresholdLab Progress Checklist

## Setup
- [x] Folder structure (`src/`, `app/`, `tests/`, `notebooks/`, `docs/charts/`)
- [x] `requirements.txt`
- [x] Virtual environment & dependencies installed

## Phase 1: Simulator
- [x] `src/simulator.py` (`simulate_experiment`)
- [x] `docs/assumptions.md`

## Phase 2: Stats Engine
- [x] `src/stats_engine.py` (power/sample size, SRM, conversion z-test, AOV Welch/MWU, margin test, CUPED, bunching summary, segment effects with BH)

## Phase 3: Self-Validation
- [x] `src/validation.py` (Monte Carlo Type I error, empirical power, peeking demo + O'Brien-Fleming alpha spending)
- [x] Validation charts saved to `docs/charts/`

## Phase 4: Economics
- [x] `src/economics.py` (`break_even_lift`, `annualized_impact`, `sensitivity_table`, `decision`)

## Phase 5: Tests
- [x] `tests/test_stats.py`
- [x] `tests/test_economics.py`
- [x] All `pytest` tests passing

## Phase 6: Streamlit App
- [x] `app/streamlit_app.py`
- [x] App smoke-tested

## Phase 7: Notebook & Docs
- [x] `notebooks/analysis.ipynb`
- [x] `docs/decision_memo.md`
- [x] `docs/phase_notes.md`
- [x] `README.md`
