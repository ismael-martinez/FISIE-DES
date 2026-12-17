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
STEP = 0.2
TIME_COL = "Time"


# Columns to average for each profile.
PROFILE_COLUMNS = {
    "ablation": [
        "audit_cycle",
        "fog_count",
        "avg_reliability",
        "false_payment_rate",
        "false_payments",
        "verification_cost",
        "avg_profit",
    ],
    "oracle": [
        "audit_cycle",
        "fog_count",
        "oracle_rate",
        "verification_cost",
        "false_payment_rate",
        "false_payments",
    ],
}

MIXED_COLUMNS = [
    "audit_cycle",
    "fog_count",
    "avg_reliability",
    "oracle_rate",
    "verification_cost",
    "false_payment_rate",
    "false_payments",
    "avg_profit",
]

# Subprofiles to process for each profile.
SUBPROFILES = {
    "ablation": ["reponly", "colonly"],
    "oracle": ["dynamic", "min", "max", "reactive"],
}


# ============================================================
# Data merging
# ============================================================

class FisieDataFrames:

    def __init__(self, filenames, columns, time_col=TIME_COL):
        self.time_col = time_col
        self.columns = columns

        self.dataframes = []
        self.indices = []

        for filename in filenames:
            df = pd.read_csv(filename, low_memory=False,
            dtype={
                "oracle_audit": "string",
                "audit_passed": "string",
            })

            required = [time_col] + columns
            missing = set(required) - set(df.columns)

            if missing:
                raise ValueError(
                    f"{filename} is missing columns: {missing}"
                )

            df = df[required].copy()
            df[time_col] = pd.to_numeric(df[time_col], errors="coerce")
            df = df.dropna(subset=[time_col])
            df = df.sort_values(time_col).reset_index(drop=True)

            if df.empty:
                raise ValueError(f"No usable data in {filename}")

            self.dataframes.append(df)
            self.indices.append(0)

    def get_merged_data(self, step=STEP):
        """
        At each target time k*step, take the latest observation
        at or before that time from each simulation and average
        the selected values.
        """

        # Avoid extrapolating beyond the end of any simulation.
        end_time = min(
            df[self.time_col].max()
            for df in self.dataframes
        )

        target_times = np.arange(
            step,
            end_time + 1e-9,
            step
        )

        merged_rows = []

        for target_time in target_times:
            values = []

            for i, df in enumerate(self.dataframes):
                idx = self.indices[i]

                # Advance to the latest observation <= target_time.
                while (
                    idx + 1 < len(df)
                    and df.loc[idx + 1, self.time_col] <= target_time
                ):
                    idx += 1

                self.indices[i] = idx

                # There must be an observation available for every run.
                if df.loc[idx, self.time_col] > target_time:
                    raise ValueError(
                        f"No observation at or before {target_time}"
                    )

                values.append(df.loc[idx, self.columns])

            # Average each metric across the simulations.
            avg_values = pd.concat(values).groupby(level=0).mean()

            row = {self.time_col: target_time}
            row.update(avg_values.to_dict())
            merged_rows.append(row)

        return pd.DataFrame(merged_rows)


# ============================================================
# Strategy profile
# ============================================================

def merge_strategy(strategy):
    """
    Reads the 50 strategy simulation files, filters the requested
    strategy, and writes one merged file for that strategy.
    """

    filenames = [
        SIM_DIR / f"fisie_state_data_strategy_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    # Support either string-valued or name-valued Strategy enums.
    strategy_name = strategy.name.lower()
    strategy_value = str(strategy.value)

    dataframes = []

    for filename in filenames:
        df = pd.read_csv(filename, low_memory=False,
    dtype={
        "oracle_audit": "string",
        "audit_passed": "string",
    })

        required = [
            "strategy",
            TIME_COL,
            "audit_cycle",
            "fog_count",
            "avg_reliability",
            "avg_profit",
        ]

        missing = set(required) - set(df.columns)
        if missing:
            raise ValueError(
                f"{filename} is missing columns: {missing}"
            )

        # Match either the enum name or its value.
        strategy_col = df["strategy"].astype(str).str.lower()

        mask = (
            (strategy_col == strategy_name)
            | (strategy_col == strategy_value.lower())
        )

        df = df.loc[mask, required].copy()

        if df.empty:
            raise ValueError(
                f"No rows found for strategy {strategy_name} "
                f"in {filename}"
            )

        df = df.drop(columns=["strategy"])
        dataframes.append(df)

    merger = FisieDataFrames(
        filenames=[],
        columns=[]
    )

    # Initialize directly from the filtered DataFrames.
    merger.dataframes = [
        df.sort_values(TIME_COL).reset_index(drop=True)
        for df in dataframes
    ]
    merger.indices = [0] * NUM_SIMULATIONS
    merger.columns = [
        "audit_cycle",
        "fog_count",
        "avg_reliability",
        "avg_profit",
    ]

    merged = merger.get_merged_data()

    output_name = (
        f"fisie_state_data_strategy_{strategy_name}_merged.csv"
    )

    merged.to_csv(MERGED_DIR / output_name, index=False)
    print(f"Created {output_name}")


# ============================================================
# Ablation and oracle profiles
# ============================================================

def merge_profile(profile, subprofile):
    """
    Reads the 50 files for one profile/subprofile combination
    and writes their averaged data.
    """

    filenames = [
        SIM_DIR
        / f"fisie_state_data_{profile}_{subprofile}_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    columns = PROFILE_COLUMNS[profile]

    merger = FisieDataFrames(
        filenames=filenames,
        columns=columns
    )

    print(f"Starting to merge {profile}, {subprofile}")
    merged = merger.get_merged_data()

    output_name = (
        f"fisie_state_data_{profile}_{subprofile}_merged.csv"
    )

    merged.to_csv(MERGED_DIR / output_name, index=False)
    print(f"Created {output_name}")

# ============================================================
# Mixed baseline profile
# ============================================================

def merge_mixed():
    """
    Reads the 50 mixed baseline simulation files
    and writes their averaged data.
    """

    filenames = [
        SIM_DIR / f"fisie_state_data_mixed_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    merger = FisieDataFrames(
        filenames=filenames,
        columns=MIXED_COLUMNS
    )

    print("Starting to merge mixed baseline")
    merged = merger.get_merged_data()

    output_name = "fisie_state_data_baseline_merged.csv"

    merged.to_csv(MERGED_DIR / output_name, index=False)
    print(f"Created {output_name}")

# ============================================================
# Main
# ============================================================

# ============================================================
# Main
# ============================================================

# ============================================================
# Main
# ============================================================

if __name__ == "__main__":

    # Strategy: one output file per strategy.
    for strategy in Strategy:
        merge_strategy(strategy)

    # Ablation and oracle: one output per subprofile.
    for profile, subprofiles in SUBPROFILES.items():
        for subprofile in subprofiles:
            merge_profile(profile, subprofile)

    # Mixed baseline: one independent output.
    merge_mixed()