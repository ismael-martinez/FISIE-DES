
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path


# ============================================================
# Directories and configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
MERGED_DIR = BASE_DIR / "merged"
SURVIVAL_DIR = BASE_DIR / "survival"

STRATEGIES = [
    "Conservative",
    "Aggressive",
    "Opportunistic",
    "Reactive",
    "Honest",
]

SUBPROFILES = {
    "ablation": ["reponly", "colonly", "mixed"],
    "oracle": ["min", "max", "mid", "dynamic"],
}

LEGEND_LABELS = {
    "reponly": "Rep.",
    "colonly": "Col.",
    "mixed": "Mixed.",
    "min": "Min",
    "max": "Max",
    "mid": "Mid",
    "dynamic": "Dynamic",
}

# Metrics to plot. Edit these lists as needed.
PLOT_COLUMNS = {
    "strategy": ["avg_reliability", "avg_profit"],
    "ablation": ["avg_reliability", "false_payment_rate", "false_payments"],
    "oracle": ["false_payment_rate", "verification_cost", "false_payments"],
}

# Original plotting styles.
COLOURS = [
    "#0072B2", "#F54A00", "#E69F00",
    "#009E73", "#AA00AA"
]
MARKERS = ["p", "H", "*", "^", "v"]
DASHES = [
    "-",
    "--",
    ":",
    "-.",
    (0, (4, 1, 1, 1, 1, 1)),
]

FIGSIZE = (9, 6.5)

# Labels and titles for each metric.
METRIC_LABELS = {
    "avg_reliability": r"Avg. Reliability $s_f(t)$",
    "avg_profit": r"Avg. Net Profit $\psi_f(t)$",
    "false_payment_rate": "False Payment Rate",
    "verification_cost": "Verification Cost",
    "false_payments": "False Payments",
}

METRIC_TITLES = {
    "avg_reliability": "Reliability over Time",
    "avg_profit": "Net Profit over Time",
    "false_payment_rate": "False Payment Rate over Time",
    "verification_cost": "Verification Cost over Time",
    "false_payments": "False Payments over Time",
}


# ============================================================
# Helpers
# ============================================================

def get_marker_indices(time, ejection_times):
    """
    Convert ejection times into indices of the nearest
    observations in the merged time series.
    """
    time = np.asarray(time)
    indices = []

    for t in ejection_times:
        idx = np.searchsorted(time, t)

        if idx == 0:
            nearest = 0
        elif idx == len(time):
            nearest = len(time) - 1
        elif abs(time[idx] - t) < abs(time[idx - 1] - t):
            nearest = idx
        else:
            nearest = idx - 1

        indices.append(nearest)

    return sorted(set(indices))


def get_ejection_times(df, column, value):
    """
    Extract mean ejection times for one strategy or subprofile.
    """
    subset = df[df[column] == value]
    return subset["mean_time"].to_list()


def format_plot(metric, title_suffix):
    plt.xlabel(r"Time $t$", fontsize=12)
    plt.ylabel(METRIC_LABELS[metric], fontsize=12)
    plt.title(
        f"{METRIC_TITLES[metric]} {title_suffix}",
        fontsize=14
    )
    plt.tight_layout()


# ============================================================
# Strategy plots
# ============================================================

def plot_strategy(metric):

    ejection_df = pd.read_csv(
        SURVIVAL_DIR / "fisie_ejection_times_strategy.csv"
    )

    plt.figure(figsize=FIGSIZE)

    for i, strategy in enumerate(STRATEGIES):

        filename = (
            MERGED_DIR
            / f"fisie_state_data_strategy_{strategy.lower()}_merged.csv"
        )

        df = pd.read_csv(filename)

        time = df["Time"]
        values = df[metric]

        ejection_times = get_ejection_times(
            ejection_df, "strategy", strategy
        )

        markers_on = get_marker_indices(time, ejection_times)

        plt.plot(
            time,
            values,
            color=COLOURS[i],
            label=strategy,
            linestyle=DASHES[i],
            marker=MARKERS[i],
            markevery=markers_on,
        )

    format_plot(metric, "by Strategy")

    plt.legend(
        title="Legend — Strategies",
        title_fontproperties={"weight": "bold", "size": "small"},
        loc=0,
        markerfirst=True,
        handlelength=3,
    )

    plt.show()


# ============================================================
# Ablation and oracle plots
# ============================================================

def plot_profile(profile, metric):

    subprofiles = SUBPROFILES[profile]

    plt.figure(figsize=FIGSIZE)

    # Load all survival results for this profile.
    survival_filename = (
        SURVIVAL_DIR / f"fisie_ejection_times_{profile}.csv"
    )
    survival_df = pd.read_csv(survival_filename)

    for i, subprofile in enumerate(subprofiles):

        merged_filename = (
            MERGED_DIR
            / f"fisie_state_data_{profile}_{subprofile}_merged.csv"
        )

        df = pd.read_csv(merged_filename)

        time = df["Time"]
        values = df[metric]

        ejection_times = get_ejection_times(
            survival_df, "subprofile", subprofile
        )

        markers_on = get_marker_indices(time, ejection_times)

        plt.plot(
            time,
            values,
            color=COLOURS[i],
            label=LEGEND_LABELS[subprofile],
            linestyle=DASHES[i],
            marker=MARKERS[i],
            markevery=markers_on,
        )

    title_suffix = (
        "by Ablation Configuration"
        if profile == "ablation"
        else "by Oracle Policy"
    )

    legend_title = (
        "Legend — Ablation"
        if profile == "ablation"
        else "Legend — Oracle Policy"
    )

    format_plot(metric, title_suffix)

    plt.legend(
        title=legend_title,
        title_fontproperties={"weight": "bold", "size": "small"},
        loc=0,
        markerfirst=True,
        handlelength=3,
    )

    plt.show()

def plot_oracle_cost_effectiveness():

    subprofiles = SUBPROFILES["oracle"]

    fig, axes = plt.subplots(
        2, 1,
        figsize=(9, 9),
        sharex=True
    )

    metrics = [
        ("false_payments", "Cumulative False Payments"),
        ("verification_cost", "Cumulative Verification Cost"),
    ]

    for i, subprofile in enumerate(subprofiles):

        merged_filename = (
            MERGED_DIR
            / f"fisie_state_data_oracle_{subprofile}_merged.csv"
        )

        survival_filename = (
            SURVIVAL_DIR
            / f"fisie_ejection_times_oracle_{subprofile}.csv"
        )

        df = pd.read_csv(merged_filename)
        ejection_df = pd.read_csv(survival_filename)

        time = df["Time"]

        ejection_times = get_ejection_times(
            ejection_df, "subprofile", subprofile
        )

        markers_on = get_marker_indices(time, ejection_times)

        for ax, (metric, ylabel) in zip(axes, metrics):

            ax.plot(
                time,
                df[metric],
                color=COLOURS[i],
                label=subprofile,
                linestyle=DASHES[i],
                marker=MARKERS[i],
                markevery=markers_on,
            )

            ax.set_ylabel(ylabel, fontsize=12)
            ax.grid(alpha=0.2)

    axes[0].set_title(
        "False Payments and Verification Cost by Oracle Policy",
        fontsize=14
    )

    axes[1].set_xlabel(r"Time $t$", fontsize=12)

    axes[0].legend(
        title="Oracle Policy",
        title_fontproperties={"weight": "bold", "size": "small"},
        loc="best",
    )

    plt.tight_layout()
    plt.show()


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    # Strategy plots.
    for metric in PLOT_COLUMNS["strategy"]:
        plot_strategy(metric)

    # Ablation plots.
    for metric in PLOT_COLUMNS["ablation"]:
        plot_profile("ablation", metric)

    # Oracle plots.
    # for metric in PLOT_COLUMNS["oracle"]:
    #     plot_profile("oracle", metric)
    plot_oracle_cost_effectiveness()
    plot_profile("oracle", "false_payment_rate")
