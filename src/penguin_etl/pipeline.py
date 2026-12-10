"""Extract, transform and load the Palmer Penguins dataset.

Run as ``python -m penguin_etl.pipeline --input data/penguins.csv --output-dir output``.
"""
import argparse
import logging
import os
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

logger = logging.getLogger("penguin_etl")

EXPECTED_COLUMNS = [
    "species", "island", "bill_length_mm", "bill_depth_mm",
    "flipper_length_mm", "body_mass_g", "sex", "year",
]
MEASUREMENTS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SUMMARY_FILE = "penguin_summary.csv"
DB_TABLE = "penguin_summary"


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


def build_db_url(env=None):
    """Build a MySQL URL from DB_* environment variables.

    Returns None when DB_HOST is not set, which disables the database load.
    Variables: DB_HOST, DB_PORT (default 3306), DB_USER, DB_PASSWORD, DB_NAME.
    """
    env = os.environ if env is None else env
    host = env.get("DB_HOST")
    if not host:
        return None
    user = env.get("DB_USER", "")
    password = env.get("DB_PASSWORD", "")
    port = env.get("DB_PORT", "3306")
    name = env.get("DB_NAME", "")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


def load_to_db(summary, db_url, table=DB_TABLE):
    """Replace ``table`` in the database at ``db_url`` with ``summary``; return rows written."""
    engine = create_engine(db_url)
    try:
        summary.to_sql(table, engine, if_exists="replace", index=False)
    finally:
        engine.dispose()
    return len(summary)


def run(input_path, output_dir, db_url=None):
    """Run extract -> transform -> load and return run metrics.

    If ``db_url`` is given, the summary is also loaded into that database.
    """
    start = time.perf_counter()
    raw = extract(input_path)
    summary, clean, rejected = transform(raw)
    out_path = load(summary, output_dir)
    db_rows = load_to_db(summary, db_url) if db_url else 0
    metrics = {
        "records_read": len(raw),
        "duplicates_removed": len(raw) - len(raw.drop_duplicates()),
        "records_rejected": rejected,
        "records_clean": len(clean),
        "summary_rows_written": len(summary),
        "output_file": str(out_path),
        "db_rows_written": db_rows,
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
    run(args.input, args.output_dir, build_db_url())


if __name__ == "__main__":
    main()
