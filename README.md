# Palmer Penguins Containerized ETL Pipeline

Purpose: extract the Palmer Penguins CSV, clean it, and save the average body mass (kg) of each species/island group. Everything runs in one Docker container.

![Architecture](assets/architecture.svg)

## Data
`data/penguins.csv` (344 penguins) from the [palmerpenguins](https://allisonhorst.github.io/palmerpenguins/) package by Allison Horst, Alison Hill and Kristen Gorman (CC0). Raw file: https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv. Original data: Gorman, Williams & Fraser (2014), *PLoS ONE* 9(3): e90081.

## Pipeline
1. **Extract**: read the CSV and verify that all expected columns exist.
2. **Transform**: coerce measurements to numeric; drop exact duplicates; reject rows with a missing or non-positive measurement; add `body_mass_kg` (g / 1000); average mass and count by species and island.
3. **Load**: write `output/penguin_summary.csv` (mounted from the host, so it persists after the container exits).

Run metrics (records read, duplicates removed, rejected, written to file and database, elapsed seconds) are printed to the console.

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

## Optional: also load into a MySQL database
The same summary can be loaded into a MySQL table `penguin_summary` in addition to the CSV file. Credentials are read from environment variables (see `.env.example`); if `DB_HOST` is not set, the database step is skipped and the default command above works unchanged.
```bash
cp .env.example .env          # then edit the passwords in .env (never commit .env)
docker compose run --rm etl   # starts MySQL, then runs the pipeline (CSV + database)
docker compose exec db mysql -u penguin -p penguins -e "SELECT * FROM penguin_summary;"   # enter DB_PASSWORD
docker compose down -v        # stop and remove the database
```

## Run the published image (no build needed)
The image is published to the GitHub Container Registry with a version tag:
```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/vler27/penguin-etl:1.0
```
Publish it yourself (needs a GitHub token with `write:packages` in `$GHCR_TOKEN`):
```bash
echo "$GHCR_TOKEN" | docker login ghcr.io -u vler27 --password-stdin
docker tag penguin-etl:1.0 ghcr.io/vler27/penguin-etl:1.0
docker push ghcr.io/vler27/penguin-etl:1.0
```
Then set the package visibility to Public on GitHub (profile -> Packages -> penguin-etl -> Package settings).

## Tests
`tests/test_pipeline.py` uses `tests/sample_penguins.csv` (8 rows incl. a duplicate, an all-missing row and a negative mass) to cover extraction, transformation, invalid/missing data, loading and the complete pipeline.

## Configuration
None required for the default run. The optional MySQL load uses the variables in `.env.example`. Override paths with `--input` and `--output-dir`.

## License
MIT, see `LICENSE`. Data is CC0.
