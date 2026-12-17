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
    "oracle": ["dynamic", "min", "max", "mid", "reactive"],
}

PERCENTILES = [0.75, 0.50, 0.25, 0.00]


# ============================================================
# Ejection-time calculations
# ============================================================

class FisieData:

    def __init__(self, filenames, strategy=None):
        self.dataframes = []
        self.indices = []

        for filename in filenames:
            df = pd.read_csv(
                filename,
                low_memory=False,
                dtype={
                    "oracle_audit": "string",
                    "audit_passed": "string",
                }
            )

            if strategy is not None:
                strategy_name = strategy.name.lower()
                strategy_value = str(strategy.value).lower()
                strategy_col = df["strategy"].astype(str).str.lower()

                df = df[
                    (strategy_col == strategy_name)
                    | (strategy_col == strategy_value)
                ]

            df = df[["Time", "fog_count"]].copy()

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

            self.dataframes.append(df)
            self.indices.append(0)

    def get_ejection_times(self, percentiles=PERCENTILES,
                           strategy=False):
        """
        Advance each simulation iterator through the percentile
        thresholds, recording the first crossing time.
        """

        thresholds = []

        # Calculate a separate threshold for each simulation.
        for df in self.dataframes:
            initial_count = df.iloc[0]["fog_count"]

            if strategy:
                thresholds.append({
                    p: p * initial_count
                    for p in percentiles
                })

            else:
                honest_count = df.iloc[-1]["fog_count"]
                subhonest_count = initial_count - honest_count

                if subhonest_count <= 0:
                    raise ValueError(
                        "No subhonest population identified."
                    )

                thresholds.append({
                    p: honest_count + p * subhonest_count
                    for p in percentiles
                })

        # Store crossing times for each percentile.
        simulation_times = {p: [] for p in percentiles}

        # Process percentiles in descending order.
        for p in percentiles:

            for i, df in enumerate(self.dataframes):
                idx = self.indices[i]
                threshold = thresholds[i][p]

                # Advance until the threshold is reached.
                while (
                    idx < len(df)
                    and df.loc[idx, "fog_count"] > threshold
                ):
                    idx += 1

                if idx == len(df):
                    raise ValueError(
                        f"Simulation {i} never reached the "
                        f"{p:.0%} remaining-population threshold "
                        f"({threshold}). Minimum observed count: "
                        f"{df['fog_count'].min()}."
                    )

                simulation_times[p].append(df.loc[idx, "Time"])

                # Preserve the iterator position for the next percentile.
                self.indices[i] = idx

        # Aggregate results across simulations.
        results = {}

        for p in percentiles:
            times = np.asarray(simulation_times[p])

            results[p] = {
                "percent_remaining": p,
                "mean_time": np.mean(times),
                "std_time": np.std(times),
                "min_time": np.min(times),
                "max_time": np.max(times),
            }

        return pd.DataFrame(results.values())


def get_strategy_ejection_times(strategy):

    # Honest nodes are not expected to be ejected.
    if strategy.name.lower() == "honest":
        return None

    filenames = [
        SIM_DIR / f"fisie_state_data_strategy_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    data = FisieData(filenames, strategy=strategy)

    results = data.get_ejection_times(strategy=True)
    results.insert(0, "strategy", strategy.name)

    return results


def get_profile_ejection_times(profile, subprofile):
    if subprofile in ['mid', 'mixed']:
        filenames = [SIM_DIR / f"fisie_state_data_mixed_{i}.csv"
                     for i in range(NUM_SIMULATIONS)]
    else:
        filenames = [
            SIM_DIR / f"fisie_state_data_{profile}_{subprofile}_{i}.csv"
            for i in range(NUM_SIMULATIONS)
        ]

    data = FisieData(filenames)
    results = data.get_ejection_times()

    results.insert(0, "subprofile", subprofile)

    return results

# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    # Strategy: one row per strategy and percentile.
    strategy_results = []

    for strategy in Strategy:
        results = get_strategy_ejection_times(strategy)

        if results is not None:
            strategy_results.append(results)

    strategy_results = pd.concat(
        strategy_results,
        ignore_index=True
    )

    strategy_results.to_csv(
        SURVIVAL_DIR / "fisie_ejection_times_strategy.csv",
        index=False
    )

    print("Created fisie_ejection_times_strategy.csv")

    # Ablation and oracle: one output per profile.
    for profile, subprofiles in SUBPROFILES.items():

        profile_results = []

        for subprofile in subprofiles:
            results = get_profile_ejection_times(
                profile,
                subprofile
            )

            profile_results.append(results)

        profile_results = pd.concat(
            profile_results,
            ignore_index=True
        )

        output_name = f"fisie_ejection_times_{profile}.csv"

        profile_results.to_csv(
            SURVIVAL_DIR / output_name,
            index=False
        )

        print(f"Created {output_name}")