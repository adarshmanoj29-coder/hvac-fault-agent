"""Shrink the LBNL chiller plant CSVs from 1-minute to 15-minute averages and label each scenario.

Input:  data/*.csv (24 files, about 400 MB each)
Output: data/processed/chiller_plant_15min.parquet (one table, all scenarios)
"""
import re
import time
from pathlib import Path

import pandas as pd

RAW = Path("data")
OUT = Path("data/processed")
STEP = "15min"


def label(stem):
    """Fault type and severity from the file name, following Table 4 of the LBNL inventory PDF."""
    name = stem.replace("ChillerPlant", "").lstrip("_")
    if name == "":
        return "Fault free", "none", True
    rules = [
        (r"coolingtower_bias_(-?\d+)$", "Cooling tower 1 leaving water temperature sensor bias", lambda v: f"{int(v):+d} C", True),
        (r"chiller_bias_(-?\d+)$", "Chiller 1 leaving chilled water temperature sensor bias", lambda v: f"{int(v):+d} C", True),
        (r"secondary_chilled_water_pressure_bias_(-?\d+)$", "Secondary loop differential pressure sensor bias", lambda v: f"{int(v):+d}%", True),
        (r"bypass_leakage_(\d+)$", "Three-way valve leakage (condenser loop)", lambda v: f"{int(v)}%", True),
        (r"bypass_stuck_(\d+)$", "Three-way valve stuck (condenser loop)", lambda v: f"{int(v)}%", True),
        (r"coolingtower_fouling_(\d+)$", "Cooling tower heat exchanger fouling", lambda v: f"{int(v)}% of normal heat transfer", True),
        (r"chiller_fouling_(\d+)$", "Chiller fouling (not in the inventory PDF)", lambda v: f"{int(v)}%", False),
        (r"coolingtower_PI$", "Badly tuned PI loop, condenser water supply temperature", lambda v: "faulted", True),
    ]
    for pattern, fault, severity, documented in rules:
        m = re.match(pattern, name)
        if m:
            return fault, severity(m.group(1) if m.groups() else None), documented
    raise ValueError(f"Unknown file name: {stem}")


def shrink(path):
    sums, counts = None, None
    for chunk in pd.read_csv(path, chunksize=200_000):
        t = pd.to_datetime(chunk.pop("Datetime")).dt.floor(STEP)
        g = chunk.groupby(t)
        s, c = g.sum(), g.count()
        sums = s if sums is None else sums.add(s, fill_value=0)
        counts = c if counts is None else counts.add(c, fill_value=0)
    df = (sums / counts).reset_index().rename(columns={"Datetime": "timestamp"})
    fault, severity, documented = label(path.stem)
    df.insert(1, "scenario", path.stem)
    df.insert(2, "fault_type", fault)
    df.insert(3, "severity", severity)
    df.insert(4, "documented", documented)
    return df


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(RAW.rglob("ChillerPlant*.csv"))
    print(f"Found {len(files)} CSV files")
    parts = []
    for i, path in enumerate(files, start=1):
        began = time.time()
        df = shrink(path)
        parts.append(df)
        print(f"{i:2d}/{len(files)} {path.name:62s} {len(df):6d} rows  {time.time() - began:5.1f} s  [{df['fault_type'].iloc[0]}]")
    table = pd.concat(parts, ignore_index=True)
    out = OUT / "chiller_plant_15min.parquet"
    table.to_parquet(out, index=False)
    print(f"\nSaved {out}: {len(table):,} rows, {table.shape[1]} columns, "
          f"{out.stat().st_size / 1e6:.0f} MB, {table['scenario'].nunique()} scenarios")
    print(f"Time range: {table['timestamp'].min()} to {table['timestamp'].max()}")
