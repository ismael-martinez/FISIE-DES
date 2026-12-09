import numpy as np
import pandas as pd
from StrategyDistributions import Strategy

from pathlib import Path

BASE_DIR = Path(".")
SIM_DIR = BASE_DIR / "sim"
MERGED_DIR = BASE_DIR / "merged"
SURVIVAL_DIR = BASE_DIR / "survival"

MERGED_DIR.mkdir(exist_ok=True)
SURVIVAL_DIR.mkdir(exist_ok=True)

# ============================================================
# Configuration
# ============================================================

NUM_SIMULATIONS = 50

SUBPROFILES = {
    "ablation": ["reponly", "colonly", "mixed"],
    "oracle": ["dynamic", "min", "max"],
}

PERCENTILES = [0.75, 0.50, 0.25, 0.00]


# ============================================================
# Ejection-time calculations
# ============================================================

def get_ejection_times(filenames, percentiles=PERCENTILES):
    """
    Calculate the time at which each simulation reaches each
    remaining subhonest-population threshold.

    The final fog_count is treated as the honest-node baseline.
    """

    simulation_times = {p: [] for p in percentiles}

    for filename in filenames:
        df = pd.read_csv(filename)

        required = ["Time", "fog_count"]
        missing = set(required) - set(df.columns)

        if missing:
            raise ValueError(
                f"{filename} is missing columns: {missing}"
            )

        df = df[required].copy()
        df["Time"] = pd.to_numeric(df["Time"], errors="coerce")
        df["fog_count"] = pd.to_numeric(
            df["fog_count"], errors="coerce"
        )

        df = (
            df.dropna()
              .sort_values("Time")
              .reset_index(drop=True)
        )

        if df.empty:
            raise ValueError(f"No usable data in {filename}")

        initial_count = df.iloc[0]["fog_count"]
        honest_count = df.iloc[-1]["fog_count"]

        subhonest_count = initial_count - honest_count

        if subhonest_count <= 0:
            raise ValueError(
                f"No subhonest population identified in {filename}"
            )

        for p in percentiles:
            threshold = honest_count + p * subhonest_count

            crossing = df[df["fog_count"] <= threshold]

            if crossing.empty:
                raise ValueError(
                    f"{filename} never reached the {p:.0%} "
                    f"remaining-population threshold."
                )

            crossing_time = crossing.iloc[0]["Time"]
            simulation_times[p].append(crossing_time)

    # Aggregate across simulations.
    results = []

    for p in percentiles:
        times = np.asarray(simulation_times[p])

        results.append({
            "percent_remaining": p,
            "mean_time": np.mean(times),
            "std_time": np.std(times),
            "min_time": np.min(times),
            "max_time": np.max(times),
        })

    return pd.DataFrame(results)


# ============================================================
# Strategy profile
# ============================================================

def get_strategy_ejection_times(strategy):
    filenames = [
        SIM_DIR / f"fisie_state_data_strategy_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    strategy_name = strategy.name

    # Each simulation contains all strategies.
    filtered_filenames = []

    for filename in filenames:
        df = pd.read_csv(filename)

        df = df[df["strategy"] == strategy_name][
            ["Time", "fog_count"]
        ]

        if df.empty:
            raise ValueError(
                f"No data for {strategy_name} in {filename}"
            )

        # Use temporary filtered files only in memory.
        filtered_filenames.append(df.reset_index(drop=True))

    # Calculate directly from the filtered DataFrames.
    simulation_times = {p: [] for p in PERCENTILES}

    for df in filtered_filenames:
        df = df.sort_values("Time").reset_index(drop=True)

        initial_count = df.iloc[0]["fog_count"]

        for p in PERCENTILES:
            threshold = p * initial_count
            crossing = df[df["fog_count"] <= threshold]

            if crossing.empty:
                raise ValueError(
                    f"{strategy_name} never reached {p:.0%} "
                    "remaining population."
                )

            simulation_times[p].append(
                crossing.iloc[0]["Time"]
            )

    results = []

    for p in PERCENTILES:
        times = np.asarray(simulation_times[p])

        results.append({
            "strategy": strategy_name,
            "percent_remaining": p,
            "mean_time": np.mean(times),
            "std_time": np.std(times),
            "min_time": np.min(times),
            "max_time": np.max(times),
        })

    return pd.DataFrame(results)


# ============================================================
# Profile/subprofile processing
# ============================================================

def get_profile_ejection_times(profile, subprofile):
    filenames = [
        BASE_DIR
        / f"fisie_state_data_{profile}_{subprofile}{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    results = get_ejection_times(filenames)

    results.insert(0, "subprofile", subprofile)
    results.insert(0, "profile", profile)

    return results


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    # Strategy: one row per strategy and percentile.
    strategy_results = []

    for strategy in Strategy:
        strategy_results.append(
            get_strategy_ejection_times(strategy)
        )

    strategy_results = pd.concat(
        strategy_results,
        ignore_index=True
    )

    strategy_results.to_csv(
        SURVIVAL_DIR / "fisie_ejection_times_strategy.csv",
        index=False
    )

    # Ablation and oracle: one output per subprofile.
    for profile, subprofiles in SUBPROFILES.items():

        for subprofile in subprofiles:
            results = get_profile_ejection_times(
                profile,
                subprofile
            )

            output_name = (
                f"fisie_ejection_times_{profile}_"
                f"{subprofile}.csv"
            )

            results.to_csv(
                BASE_DIR / output_name,
                index=False
            )

            print(f"Created {output_name}")

    print("Created fisie_ejection_times_strategy.csv")