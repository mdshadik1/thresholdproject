"""Self-validation suite: Monte Carlo Type I error, empirical power, and peeking/OBF."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

from src.simulator import simulate_experiment
from src.stats_engine import conversion_ztest, sample_size_two_proportions


def validate_type1_error(
    n_sims: int = 1000,
    n_users: int = 2000,
    alpha: float = 0.05,
    seed: int = 100,
) -> dict[str, Any]:
    """Run Monte Carlo simulations under H0 to verify false-positive rate ~ alpha."""
    p_values = np.empty(n_sims, dtype=float)
    for i in range(n_sims):
        df = simulate_experiment(
            n_users=n_users,
            true_conv_lift=0.0,
            bunching_strength=0.0,
            srm_strength=0.0,
            novelty_strength=0.0,
            seed=seed + i,
        )
        res = conversion_ztest(df, alpha=alpha)
        p_values[i] = res["p_value"]

    fpr = float(np.mean(p_values < alpha))
    return {
        "n_sims": n_sims,
        "n_users": n_users,
        "target_alpha": alpha,
        "empirical_fpr": fpr,
        "p_values": p_values,
    }


def validate_empirical_power(
    n_sims: int = 500,
    mde: float = 0.025,
    alpha: float = 0.05,
    target_power: float = 0.80,
    seed: int = 2000,
) -> dict[str, Any]:
    """Verify empirical power matches theoretical sample_size_two_proportions."""
    # Estimate simulator's baseline conversion rate from a large null draw
    ref_df = simulate_experiment(
        n_users=20000,
        true_conv_lift=0.0,
        bunching_strength=0.0,
        srm_strength=0.0,
        novelty_strength=0.0,
        seed=seed - 1,
    )
    baseline = float(ref_df[ref_df["group"] == "control"]["converted"].mean())

    n_per_group = sample_size_two_proportions(
        baseline=baseline,
        mde=mde,
        alpha=alpha,
        power=target_power,
    )
    total_users = 2 * n_per_group

    rejections = 0
    for i in range(n_sims):
        df = simulate_experiment(
            n_users=total_users,
            true_conv_lift=mde,
            bunching_strength=0.0,
            srm_strength=0.0,
            novelty_strength=0.0,
            seed=seed + i,
        )
        if conversion_ztest(df, alpha=alpha)["significant"]:
            rejections += 1

    empirical_power = float(rejections / n_sims)
    return {
        "n_sims": n_sims,
        "baseline": baseline,
        "mde": mde,
        "n_per_group": n_per_group,
        "target_power": target_power,
        "empirical_power": empirical_power,
    }


def obf_p_boundaries(n_looks: int, alpha: float = 0.05) -> np.ndarray:
    """Compute O'Brien-Fleming-style two-sided p-value boundaries for `n_looks` looks.

    Uses z_k = c_obf / sqrt(k / K) where c_obf is slightly conservative (1.03 * z_{alpha/2})
    so cumulative family-wise error across K interim looks stays at or below `alpha`.
    """
    z_alpha = float(stats.norm.ppf(1.0 - alpha / 2.0))
    c_obf = z_alpha * 1.03
    info_frac = np.arange(1, n_looks + 1, dtype=float) / float(n_looks)
    z_bounds = c_obf / np.sqrt(info_frac)
    return 2.0 * (1.0 - stats.norm.cdf(z_bounds))


def validate_peeking_and_obf(
    n_sims: int = 500,
    n_days: int = 14,
    users_per_day: int = 300,
    alpha: float = 0.05,
    seed: int = 5000,
) -> dict[str, Any]:
    """Demonstrate daily peeking inflation and O'Brien-Fleming alpha-spending fix."""
    p_bounds = obf_p_boundaries(n_looks=n_days, alpha=alpha)
    naive_reject_day = []
    obf_reject_day = []

    n_users = n_days * users_per_day
    for i in range(n_sims):
        df = simulate_experiment(
            n_users=n_users,
            true_conv_lift=0.0,
            bunching_strength=0.0,
            srm_strength=0.0,
            novelty_strength=0.0,
            n_days=n_days,
            seed=seed + i,
        )
        # Sort by day for cumulative daily looks
        df_sorted = df.sort_values("day")
        days = df_sorted["day"].to_numpy()
        is_trt = (df_sorted["group"] == "treatment").to_numpy()
        conv = df_sorted["converted"].to_numpy()

        naive_hit = None
        obf_hit = None

        for d in range(1, n_days + 1):
            mask = days <= d
            trt_mask = mask & is_trt
            ctrl_mask = mask & (~is_trt)
            n1 = int(trt_mask.sum())
            n0 = int(ctrl_mask.sum())
            if n1 < 10 or n0 < 10:
                continue
            x1 = float(conv[trt_mask].sum())
            x0 = float(conv[ctrl_mask].sum())
            p1 = x1 / n1
            p0 = x0 / n0
            p_pool = (x1 + x0) / (n1 + n0)
            se = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n0))
            if se == 0:
                continue
            z = abs(p1 - p0) / se
            p_val = float(2.0 * (1.0 - stats.norm.cdf(z)))

            if naive_hit is None and p_val < alpha:
                naive_hit = d
            if obf_hit is None and p_val < p_bounds[d - 1]:
                obf_hit = d

        naive_reject_day.append(naive_hit)
        obf_reject_day.append(obf_hit)

    naive_cum_fpr = np.array(
        [np.mean([r is not None and r <= d for r in naive_reject_day]) for d in range(1, n_days + 1)]
    )
    obf_cum_fpr = np.array(
        [np.mean([r is not None and r <= d for r in obf_reject_day]) for d in range(1, n_days + 1)]
    )

    return {
        "n_sims": n_sims,
        "n_days": n_days,
        "naive_fpr": float(naive_cum_fpr[-1]),
        "obf_fpr": float(obf_cum_fpr[-1]),
        "naive_cum_fpr": naive_cum_fpr,
        "obf_cum_fpr": obf_cum_fpr,
        "obf_p_boundaries": p_bounds,
    }


def save_validation_charts(
    type1_res: dict[str, Any],
    power_res: dict[str, Any],
    peeking_res: dict[str, Any],
    charts_dir: str | Path = "docs/charts",
) -> list[Path]:
    """Generate and save validation plots to `charts_dir`."""
    out_dir = Path(charts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    # 1. Type I error p-value histogram
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.hist(type1_res["p_values"], bins=20, density=True, color="#4C78A8", edgecolor="white", alpha=0.85)
    ax.axhline(1.0, color="#E45756", linestyle="--", linewidth=1.5, label="Uniform(0, 1) expectation")
    ax.axvline(type1_res["target_alpha"], color="#222222", linestyle=":", linewidth=1.5, label="alpha = 0.05")
    ax.set_title(
        f"Null Simulation P-Value Distribution (n={type1_res['n_sims']} runs, FPR={type1_res['empirical_fpr']:.3f})"
    )
    ax.set_xlabel("p-value")
    ax.set_ylabel("Density")
    ax.legend()
    fig.tight_layout()
    p1 = out_dir / "type1_error_validation.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(p1)

    # 2. Empirical vs theoretical power bar comparison
    fig, ax = plt.subplots(figsize=(6, 4))
    labels = ["Theoretical Target", "Empirical Monte Carlo"]
    vals = [power_res["target_power"], power_res["empirical_power"]]
    bars = ax.bar(labels, vals, color=["#72B7B2", "#4C78A8"], width=0.5)
    ax.set_ylim(0, 1.0)
    ax.axhline(power_res["target_power"], color="#E45756", linestyle="--", linewidth=1.2)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.02, f"{val:.1%}", ha="center", fontweight="bold")
    ax.set_title(
        f"Power Validation (MDE={power_res['mde']:.1%}, n/group={power_res['n_per_group']:,})"
    )
    ax.set_ylabel("Power (1 - beta)")
    fig.tight_layout()
    p2 = out_dir / "power_validation.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(p2)

    # 3. Peeking vs O'Brien-Fleming cumulative FPR
    days = np.arange(1, peeking_res["n_days"] + 1)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(days, peeking_res["naive_cum_fpr"], marker="o", color="#E45756", label="Daily Peeking (p < 0.05)")
    ax.plot(days, peeking_res["obf_cum_fpr"], marker="s", color="#54A24B", label="O'Brien-Fleming Alpha Spending")
    ax.axhline(0.05, color="#222222", linestyle="--", linewidth=1.2, label="Target alpha = 5%")
    ax.set_title("Cumulative False-Positive Rate: Daily Peeking vs. O'Brien-Fleming")
    ax.set_xlabel("Experiment Day (Interim Look)")
    ax.set_ylabel("Cumulative False-Positive Rate")
    ax.set_xticks(days)
    ax.legend()
    fig.tight_layout()
    p3 = out_dir / "peeking_vs_obf.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(p3)

    return saved


def run_all_validations(charts_dir: str | Path = "docs/charts") -> dict[str, Any]:
    """Execute all three self-validation studies and save charts."""
    type1 = validate_type1_error()
    power = validate_empirical_power()
    peeking = validate_peeking_and_obf()
    paths = save_validation_charts(type1, power, peeking, charts_dir=charts_dir)
    return {
        "type1": type1,
        "power": power,
        "peeking": peeking,
        "chart_paths": [str(p) for p in paths],
    }


if __name__ == "__main__":
    results = run_all_validations()
    print(f"Type I Error FPR: {results['type1']['empirical_fpr']:.4f} (target 0.0500)")
    print(
        f"Empirical Power: {results['power']['empirical_power']:.4f} "
        f"(target {results['power']['target_power']:.4f}, n/group={results['power']['n_per_group']})"
    )
    print(f"Naive Peeking FPR: {results['peeking']['naive_fpr']:.4f}")
    print(f"O'Brien-Fleming FPR: {results['peeking']['obf_fpr']:.4f}")
    print("Saved charts:", results["chart_paths"])
