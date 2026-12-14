import csv
import numpy as np

import os
import shutil

from pathlib import Path

BASE_DIR = Path(".")
SIM_DIR = BASE_DIR / "sim"

SUBPROFILES = {
    "ablation": ["reponly", "colonly", "mixed"],
    "oracle": ["dynamic", "min", "max", "mid"],
}

NUM_SIMULATIONS = 50

for subprofile in SUBPROFILES['oracle']:
    filenames = [
        SIM_DIR
        / f"fisie_state_data_oracle_{subprofile}_{i}.csv"
        for i in range(NUM_SIMULATIONS)
    ]

    for filename in filenames:

        temp_path = f"{filename}.temp"

        with (
            open(filename, mode="r", newline="", encoding="utf-8") as infile,
            open(temp_path, mode="w", newline="", encoding="utf-8") as outfile,
        ):
            reader = csv.reader(infile)
            writer = csv.writer(outfile)

            # 1. Copy header
            header = next(reader, None)
            if header is not None:
                writer.writerow(header)

            # 2. Fix and write first data row
            first_data_row = next(reader, None)
            if first_data_row is not None:
                good_prefix = first_data_row[:7]
                fixed_suffix = [0, np.nan, np.nan]  # Replace with your fixed values

                writer.writerow(good_prefix + fixed_suffix)

            # 3. Dump the rest of the raw file bytes untouched (very fast)
            shutil.copyfileobj(infile, outfile)

        # 4. Replace original file with the fixed version
        os.replace(temp_path, filename)