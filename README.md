# Palmer Penguins Containerized ETL Pipeline

Purpose: extract the Palmer Penguins CSV, clean it, and save the average body mass (kg) of each species/island group. Everything runs in one Docker container.

![Architecture](assets/architecture.svg)

## Data
`data/penguins.csv` (344 penguins) from the [palmerpenguins](https://allisonhorst.github.io/palmerpenguins/) package by Allison Horst, Alison Hill and Kristen Gorman (CC0). Raw file: https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv. Original data: Gorman, Williams & Fraser (2014), *PLoS ONE* 9(3): e90081.

## Pipeline
1. **Extract**: read the CSV and verify that all expected columns exist.
2. **Transform**: coerce measurements to numeric; drop exact duplicates; reject rows with a missing or non-positive measurement; add `body_mass_kg` (g / 1000); average mass and count by species and island.
3. **Load**: write `output/penguin_summary.csv` (mounted from the host, so it persists after the container exits).

Run metrics (records read, duplicates removed, rejected, written, elapsed seconds) are printed to the console.

## Build, run, test (only Docker needed)
```bash
docker build -t penguin-etl:1.0 .

# Run the full pipeline; result appears in ./output/penguin_summary.csv
docker run --rm -v "$(pwd)/output:/app/output" penguin-etl:1.0

# Run the automated tests (non-zero exit status if any fail)
docker run --rm penguin-etl:1.0 python -m pytest -q
```
On Windows PowerShell use `${PWD}/output` instead of `$(pwd)/output`.

## Expected output
`expected_output/penguin_summary.csv` (342 clean rows from 344; 2 rows rejected for missing measurements):

```
species,island,count,avg_body_mass_kg
Adelie,Biscoe,44,3.71
Adelie,Dream,56,3.688
Adelie,Torgersen,51,3.706
Chinstrap,Dream,68,3.733
Gentoo,Biscoe,123,5.076
```

## Tests
`tests/test_pipeline.py` uses `tests/sample_penguins.csv` (8 rows incl. a duplicate, an all-missing row and a negative mass) to cover extraction, transformation, invalid/missing data, loading and the complete pipeline.

## Configuration
None required (no environment variables). Override paths with `--input` and `--output-dir`.

## License
MIT, see `LICENSE`. Data is CC0.
