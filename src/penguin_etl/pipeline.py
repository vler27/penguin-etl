"""Extract, transform and load the Palmer Penguins dataset.

Run as ``python -m penguin_etl.pipeline --input data/penguins.csv --output-dir output``.
"""
import argparse
import logging
import time
from pathlib import Path

import pandas as pd

logger = logging.getLogger("penguin_etl")

EXPECTED_COLUMNS = [
    "species", "island", "bill_length_mm", "bill_depth_mm",
    "flipper_length_mm", "body_mass_g", "sex", "year",
]
MEASUREMENTS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SUMMARY_FILE = "penguin_summary.csv"


def extract(path):
    """Read the raw penguins CSV, checking that all expected columns exist.

    Raises:
        FileNotFoundError: if ``path`` does not exist.
        ValueError: if required columns are missing.
    """
    df = pd.read_csv(path)
    missing = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")
    return df[EXPECTED_COLUMNS]


def transform(raw):
    """Clean the raw data and aggregate it.

    Steps: (1) coerce measurements to numeric, (2) drop exact duplicates,
    (3) reject rows with a missing or non-positive measurement,
    (4) add ``body_mass_kg``, (5) average mass by species and island.

    Returns:
        (summary, clean, rejected_count)
    """
    df = raw.copy()
    df[MEASUREMENTS] = df[MEASUREMENTS].apply(pd.to_numeric, errors="coerce")
    df = df.drop_duplicates()

    valid = df[MEASUREMENTS].notna().all(axis=1) & (df[MEASUREMENTS] > 0).all(axis=1)
    clean = df[valid].copy()
    rejected = len(df) - len(clean)

    clean["body_mass_kg"] = clean["body_mass_g"] / 1000

    summary = (
        clean.groupby(["species", "island"], as_index=False)
        .agg(count=("body_mass_kg", "size"),
             avg_body_mass_kg=("body_mass_kg", "mean"))
        .round({"avg_body_mass_kg": 3})
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    return summary, clean, rejected


def load(summary, output_dir):
    """Write the summary to ``<output_dir>/penguin_summary.csv`` and return its path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / SUMMARY_FILE
    summary.to_csv(out_path, index=False)
    return out_path


def run(input_path, output_dir):
    """Run extract -> transform -> load and return run metrics."""
    start = time.perf_counter()
    raw = extract(input_path)
    summary, clean, rejected = transform(raw)
    out_path = load(summary, output_dir)
    metrics = {
        "records_read": len(raw),
        "duplicates_removed": len(raw) - len(raw.drop_duplicates()),
        "records_rejected": rejected,
        "records_clean": len(clean),
        "summary_rows_written": len(summary),
        "output_file": str(out_path),
        "elapsed_seconds": round(time.perf_counter() - start, 3),
    }
    for key, value in metrics.items():
        logger.info("%s: %s", key, value)
    return metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/penguins.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(args.input, args.output_dir)


if __name__ == "__main__":
    main()
