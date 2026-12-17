
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path


# ============================================================
# Directories and configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
SIM_DIR = BASE_DIR / "sim"
OUTPUT_DIR = BASE_DIR

ORACLE_POLICIES = ["min", "max", "mid", "dynamic", "reactive"]

NUM_SIMULATIONS = 50
N_POINTS = 500

LEGEND_LABELS = {
    "min": "Min",
    "max": "Max",
    "mid": "Mid",
    "dynamic": "Dynamic",
    "reactive": "Reactive",
}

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

OUTPUT_FILE = OUTPUT_DIR / "fisie_ejection_times_oracle_full.csv"


# ============================================================
# Data reconstruction
# ============================================================

def reconstruct_oracle_progress_data():

    """
    Reconstruct cumulative verification cost as a function
    of the percentage of subhonest nodes remaining.

    Each simulation run is independently normalized and
    interpolated onto a common grid of N_POINTS percentages.

    The interpolated costs are then averaged across runs.

    Results are written to fisie_ejection_times_oracle_full.csv.
    """

    percentages = np.linspace(0, 100, N_POINTS)

    results = []

    for policy in ORACLE_POLICIES:

        print(f"\nProcessing oracle policy: {policy}")

        run_costs = []
        run_fog_counts = []

        for sim in range(NUM_SIMULATIONS):

            filename = (
                SIM_DIR
                / f"fisie_state_data_oracle_{policy}_{sim}.csv"
            )

            df = pd.read_csv(filename, low_memory=False)

            df = df[[
                "Time",
                "fog_count",
                "verification_cost"
            ]].dropna()

            # Preserve chronological order.
            df = df.sort_values("Time")

            # Determine this run's population range.
            min_fog_count = df["fog_count"].min()
            max_fog_count = df["fog_count"].max()

            if max_fog_count <= min_fog_count:
                raise ValueError(
                    f"Invalid fog_count range in {filename}: "
                    f"{min_fog_count} to {max_fog_count}"
                )

            # Normalize the population to percentage remaining.
            df["remaining_percent"] = (
                100
                * (df["fog_count"] - min_fog_count)
                / (max_fog_count - min_fog_count)
            )

            # Retain the first observation at each population
            # count, corresponding to the first time that
            # enforcement reaches that level.
            df = df.drop_duplicates(
                subset="fog_count",
                keep="first"
            )

            # Sort by percentage for interpolation.
            df = df.sort_values("remaining_percent")

            progress = df["remaining_percent"].to_numpy(
                dtype=float
            )
            costs = df["verification_cost"].to_numpy(
                dtype=float
            )

            # Interpolate this run onto the common grid.
            interpolated_costs = np.interp(
                percentages,
                progress,
                costs
            )

            run_costs.append(interpolated_costs)

            # Also retain the corresponding population counts.
            interpolated_counts = (
                min_fog_count
                + (percentages / 100)
                * (max_fog_count - min_fog_count)
            )

            run_fog_counts.append(interpolated_counts)

        # Convert to arrays: simulations x progress points.
        run_costs = np.asarray(run_costs)
        run_fog_counts = np.asarray(run_fog_counts)

        # Aggregate across independent simulation runs.
        mean_cost = np.mean(run_costs, axis=0)
        std_cost = np.std(run_costs, axis=0, ddof=1)

        mean_fog_count = np.mean(run_fog_counts, axis=0)

        policy_results = pd.DataFrame({
            "policy": policy,
            "remaining_percent": percentages,
            "fog_count": mean_fog_count,
            "verification_cost": mean_cost,
            "verification_cost_std": std_cost,
        })

        results.append(policy_results)

        print(
            f"  Processed {NUM_SIMULATIONS} runs."
        )

    # Combine and save all policies.
    output_df = pd.concat(results, ignore_index=True)

    output_df.to_csv(OUTPUT_FILE, index=False)

    print(f"\nReconstructed data saved to: {OUTPUT_FILE}")


# ============================================================
# Plot reconstructed data
# ============================================================

def plot_oracle_progress():

    """
    Plot mean cumulative verification cost against the
    percentage of subhonest nodes remaining.
    """

    df = pd.read_csv(OUTPUT_FILE)

    plt.figure(figsize=(9, 6.5))

    for i, policy in enumerate(ORACLE_POLICIES):
        subset = (
            df[df["policy"] == policy]
            .sort_values("remaining_percent", ascending=False)
        )

        # Mark 75%, 50%, 25%, and 0%; omit the initial 100%.
        progress = subset["remaining_percent"].to_numpy()
        marker_positions = [
            np.argmin(np.abs(progress - p))
            for p in [75, 50, 25, 0]
        ]

        plt.plot(
            subset["remaining_percent"],
            subset["verification_cost"],
            color=COLOURS[i],
            label=LEGEND_LABELS[policy],
            linestyle=DASHES[i],
            marker=MARKERS[i],
            markevery=marker_positions,
        )

    plt.title(
        "Verification Cost by Enforcement Progress",
        fontsize=14
    )

    plt.gca().invert_xaxis()
    plt.grid(alpha=0.2)

    plt.legend(
        title="Oracle Policy",
        title_fontproperties={"weight": "bold", "size": "small"},
        loc="best",
        markerfirst=True,
        handlelength=3,
    )

    plt.tight_layout()
    plt.show()


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    # Run only when the raw simulation files change.
    reconstruct_oracle_progress_data()

    # Can be run independently after reconstruction.
    plot_oracle_progress()
