"""Tests use tests/sample_penguins.csv: 8 rows = 1 duplicate, 1 all-missing row,
1 row with an invalid (negative) body mass, leaving 4 valid rows."""
from pathlib import Path

import pandas as pd
import pytest

from sqlalchemy import create_engine

from penguin_etl.pipeline import build_db_url, extract, load, load_to_db, run, transform

SAMPLE = Path(__file__).parent / "sample_penguins.csv"


def test_extract_reads_all_rows_and_fields():
    df = extract(SAMPLE)
    assert len(df) == 8
    assert list(df.columns)[:2] == ["species", "island"]
    assert df.iloc[0]["body_mass_g"] == 3750


def test_extract_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        extract(SAMPLE.parent / "nope.csv")


def test_transform_converts_grams_to_kg_and_averages():
    summary, clean, _ = transform(extract(SAMPLE))
    adelie = summary[summary.species == "Adelie"].iloc[0]
    # Adelie/Torgersen valid unique masses: 3750, 3800, 4000 -> mean 3.85 kg
    assert adelie["avg_body_mass_kg"] == 3.85
    assert adelie["count"] == 3
    assert clean.loc[clean.body_mass_g == 3750, "body_mass_kg"].iloc[0] == 3.75


def test_transform_removes_duplicates_and_rejects_invalid_rows():
    summary, clean, rejected = transform(extract(SAMPLE))
    # 8 rows - 1 duplicate = 7; of those, the all-NA row and the -10 g row are rejected
    assert rejected == 2
    assert len(clean) == 5
    assert (clean["body_mass_g"] > 0).all()
    assert clean[["bill_length_mm", "body_mass_g"]].notna().all().all()


def test_load_writes_expected_file_and_columns(tmp_path):
    summary = pd.DataFrame({"species": ["Adelie"], "island": ["Dream"],
                            "count": [2], "avg_body_mass_kg": [3.5]})
    out = load(summary, tmp_path / "nested")
    assert out.exists()
    saved = pd.read_csv(out)
    assert list(saved.columns) == ["species", "island", "count", "avg_body_mass_kg"]
    assert saved.iloc[0]["avg_body_mass_kg"] == 3.5


def test_full_pipeline_on_sample(tmp_path):
    metrics = run(SAMPLE, tmp_path)
    assert metrics["records_read"] == 8
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_rejected"] == 2
    saved = pd.read_csv(tmp_path / "penguin_summary.csv")
    assert saved.to_dict("records") == [
        {"species": "Adelie", "island": "Torgersen", "count": 3, "avg_body_mass_kg": 3.85},
        {"species": "Gentoo", "island": "Biscoe", "count": 2, "avg_body_mass_kg": 5.1},
    ]


def test_build_db_url_reads_env_and_is_disabled_without_host():
    assert build_db_url({}) is None
    url = build_db_url({"DB_HOST": "db", "DB_USER": "u", "DB_PASSWORD": "p", "DB_NAME": "penguins"})
    assert url == "mysql+pymysql://u:p@db:3306/penguins"


def test_load_to_db_saves_summary_rows(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'test.db'}"
    metrics = run(SAMPLE, tmp_path, db_url=db_url)
    assert metrics["db_rows_written"] == 2
    saved = pd.read_sql("SELECT * FROM penguin_summary", create_engine(db_url))
    assert list(saved.columns) == ["species", "island", "count", "avg_body_mass_kg"]
    assert saved.iloc[1]["avg_body_mass_kg"] == 5.1
