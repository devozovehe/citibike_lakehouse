# Citi Bike Historical Data Pipeline

An end-to-end batch data engineering pipeline that discovers, downloads, transforms, validates, and loads Citi Bike's publicly published monthly trip history data into a queryable analytics table — fully orchestrated with Apache Airflow.

## Overview

Citi Bike publishes monthly trip history files as zipped CSVs in a public S3 bucket. This project builds a production-style pipeline around that data source, focused on the patterns that matter in real data engineering work: idempotency, schema handling, and data quality gating — not just "download and dump into a table."

```
Discover  →  Download/Extract  →  Transform  →  Validate  →  Load
  (S3)         (zip → CSV)       (Polars)     (quality gate)  (DuckDB)
```

The pipeline currently runs as a standalone Python script (`run_pipeline.py`). Orchestration with Apache Airflow (TaskFlow API, `@dag` / `@task`) and containerization with Docker are designed and planned but **not yet integrated** — see [Status](#status) below.

## Architecture

```
┌──────────────────┐
│  Citi Bike S3     │
│  (public bucket)   │
└─────────┬──────────┘
          │
   ┌──────▼───────┐
   │  discover.py  │  lists bucket, diffs against loaded_files state table
   └──────┬───────┘
          │
   ┌──────▼───────┐
   │  download.py  │  streams zip, verifies integrity, extracts CSV(s)
   └──────┬───────┘
          │
   ┌──────▼───────┐
   │ transform.py  │  Polars: column normalization, type casting, derived fields
   └──────┬───────┘
          │
   ┌──────▼───────┐
   │  validate.py  │  data quality gate — row counts, nulls, timestamp order,
   └──────┬───────┘  trip duration bounds, duplicate ride_ids
          │
   ┌──────▼───────┐
   │   load.py     │  delete-then-insert into DuckDB (idempotent per file)
   └──────────────┘
          │
   ┌──────▼───────────┐
   │ stg_trips          │  analytics-ready trip table
   │ loaded_files        │  pipeline state / audit log
   └────────────────────┘
```

> **Note:** the diagram above reflects the pipeline's logical stages, all of which are implemented and runnable today via `run_pipeline.py`. Airflow orchestration (scheduling, retries, task-level visibility) and Docker containerization are designed but not yet wired into the running project — see [Status](#status).

## Status

| Component | Status |
|---|---|
| discover / download / transform / validate / load modules | ✅ Implemented |
| Standalone pipeline runner (`run_pipeline.py`) | ✅ Implemented |
| DuckDB storage layer | ✅ Implemented |
| Airflow DAG (TaskFlow API) | 🔜 Designed, not yet integrated |
| Docker / Docker Compose setup | 🔜 Planned, not yet added |
| Unit tests | 🔜 Planned |

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python | Standard for DE tooling and library support |
| Transform | Polars | Faster than pandas, Arrow-native, lazy-eval capable |
| Storage | DuckDB | Embedded, zero-infra analytics database; near-zero-copy Arrow interop with Polars |
| Orchestration *(planned)* | Apache Airflow (TaskFlow API) | Scheduling, retries, observability, industry-standard |
| Containerization *(planned)* | Docker / Docker Compose | Reproducible environment, one-command setup |
| Dependency management | uv (`pyproject.toml` / `uv.lock`) | Fast, modern lockfile-based dependency resolution |

## Key Design Decisions

**Idempotency via delete-then-insert per file.** Each load deletes any existing rows tagged with that `source_file` before inserting fresh ones, so rerunning the same month never creates duplicates. This pattern fits a monthly-batch source; a continuously-updating source (e.g. a real-time feed) would need true upsert-by-primary-key instead.

**State tracking via a `loaded_files` audit table.** Every file's load attempt — success or failure, row count, and any validation errors/warnings — is recorded. This is what lets the discovery step skip already-loaded files and gives a full audit trail without digging through logs.

**Validation with errors vs. warnings.** Not every anomaly should block a load — a small percentage of duplicate IDs or long-duration trips (lost/stolen bikes are a real phenomenon) is a warning, while a large percentage, or any zero-row file, is a hard error that blocks the load and gets logged to the state table. Thresholds are named constants, not magic numbers, so they're easy to tune.

**DuckDB over Postgres.** No server process to run, near-zero-copy interop with Polars dataframes via Arrow (no row-by-row conversion needed for inserts), and a single-file database that's trivial to inspect or ship. Tradeoff: single read-write connection at a time, which matters if this pipeline were ever parallelized across DAG tasks.

**Decoupled pipeline logic from orchestration.** All actual pipeline logic lives in plain Python modules (`discover.py`, `download.py`, `transform.py`, `validate.py`, `load.py`) and a standalone runner (`run_pipeline.py`) that can be executed with no Airflow dependency at all. The Airflow DAG is a thin wrapper that schedules, retries, and surfaces failures — not a second copy of the pipeline logic.

## Project Structure

```
src/
├── config.py                     # centralized paths, DB config, thresholds
├── discover.py                   # lists S3 bucket, diffs against loaded state
├── download.py                   # streams + verifies + extracts zip files
├── transform.py                  # Polars-based normalization and casting
├── validate.py                   # data quality checks / pass-fail gate
├── load.py                       # idempotent load into DuckDB
└── run_pipeline.py               # standalone end-to-end runner

pyproject.toml
uv.lock
```

**Planned additions** (designed, not yet added to the repo):
```
dags/
└── trip_history_backfill_dag.py   # Airflow DAG (TaskFlow API)

docker-compose.yaml
Dockerfile
requirements.txt                    # to be exported from uv.lock for the Airflow image
```

## Data Quality Checks

Run automatically before every load:
- Row count is non-zero and within an expected range
- No (or minimal) nulls in critical columns (`ride_id`, timestamps, station IDs, `member_casual`)
- `ended_at` is always after `started_at`
- Trip duration is non-negative; unusually long trips are flagged as warnings, not failures
- No (or minimal) duplicate `ride_id`s within a file

## Setup

### Prerequisites
- Python 3.11+
- `uv` for dependency management

### Run the pipeline (current, standalone)

- before running `run_pipeline.py` add your duckdb database connection as `DUCK_DB_URL` in your `.env` file in the root of your project

```bash
git clone <this-repo>
cd citibike-pipeline
uv sync
python run_pipeline.py
```


This discovers new files in the public Citi Bike bucket, downloads and extracts them, transforms and validates the data, and loads it into a local DuckDB file (`data/citibike.duckdb`).

### Planned: run via Airflow + Docker

Once the Airflow DAG and Docker setup are added, the intended workflow is:

```bash
uv export --no-hashes --format requirements-txt > requirements.txt
docker compose build
docker compose up airflow-init   # first-time setup only
docker compose up
```

Then visit `http://localhost:8080` and trigger the `citibike_trip_history_backfill` DAG. This section will be updated once that integration lands.

## Sample Analytics Queries

Once loaded, `stg_trips` supports queries like:

```sql
-- Station utilization by hour of day
SELECT start_station_name, EXTRACT(hour FROM started_at) AS hour, COUNT(*) AS trips
FROM stg_trips
GROUP BY 1, 2
ORDER BY trips DESC;

-- Member vs. casual rider trip duration patterns
SELECT member_casual, AVG(trip_duration_seconds), MEDIAN(trip_duration_seconds)
FROM stg_trips
GROUP BY member_casual;
```