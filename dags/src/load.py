import os
from datetime import UTC, datetime

import duckdb
import polars as pl
from dotenv import load_dotenv
from duckdb import DuckDBPyConnection

from config import RAW_CSV_DIR

load_dotenv()
TRIPS_TABLE = "stg_trips"


def get_connection() -> DuckDBPyConnection:
    database_url = os.getenv("DUCK_DB_URL")
    return duckdb.connect(database_url)


def ensure_tables_exist(conn: DuckDBPyConnection) -> None:
    conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {TRIPS_TABLE} (
                ride_id TEXT,
                rideable_type TEXT,
                started_at TIMESTAMP,
                ended_at TIMESTAMP,
                start_station_id TEXT,
                start_station_name TEXT,
                start_lat DOUBLE,
                start_lng DOUBLE,
                end_station_id TEXT,
                end_station_name TEXT,
                end_lat DOUBLE,
                end_lng DOUBLE,
                member_casual TEXT,
                trip_duration_seconds DOUBLE,
                source_file TEXT NOT NULL,
                loaded_at TIMESTAMP NOT NULL
            );
        """)
    conn.execute(f"""
            CREATE INDEX IF NOT EXISTS idx_{TRIPS_TABLE}_source_file
            ON {TRIPS_TABLE} (source_file);
        """)
    conn.execute("""
            CREATE TABLE IF NOT EXISTS loaded_files (
                filename TEXT PRIMARY KEY,
                loaded_at TIMESTAMP,
                row_count INTEGER,
                status TEXT,
                errors TEXT,
                warnings TEXT
            );
        """)


def delete_existing_rows(conn: DuckDBPyConnection, source_file: str) -> None:
    """Remove any rows previously loaded from this file — makes the
    load idempotent so reprocessing a file never creates duplicates."""
    conn.execute(
        f"DELETE FROM {TRIPS_TABLE} WHERE source_file = ?",
        [source_file],
    )


def insert_rows(conn: DuckDBPyConnection, df: pl.DataFrame, source_file: str) -> int:
    """Bulk insert straight from the Polars dataframe — DuckDB can
    query a Polars df directly via its Arrow interface, no row-by-row
    conversion needed. Uses BY NAME so columns map by name rather than
    position, since the dataframe and table are defined separately."""
    loaded_at = datetime.now(UTC)

    enriched = df.with_columns(
        [
            pl.lit(source_file).alias("source_file"),
            pl.lit(loaded_at).alias("loaded_at"),
        ]
    )

    conn.register("staged_df", enriched)
    conn.execute(f"INSERT INTO {TRIPS_TABLE} BY NAME SELECT * FROM staged_df")
    conn.unregister("staged_df")

    return enriched.height


def record_load_status(
    conn: DuckDBPyConnection,
    source_file: str,
    status: str,
    row_count: int,
    errors: list[str] | None = None,
    warnings: list[str] | None = None,
):
    """Upsert the state table entry for this file."""
    conn.execute(
        """
        INSERT INTO loaded_files (filename, loaded_at, row_count, status, errors, warnings)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (filename) DO UPDATE SET
            loaded_at = EXCLUDED.loaded_at,
            row_count = EXCLUDED.row_count,
            status = EXCLUDED.status,
            errors = EXCLUDED.errors,
            warnings = EXCLUDED.warnings;
    """,
        [
            source_file,
            datetime.now(UTC),
            row_count,
            status,
            "; ".join(errors) if errors else None,
            "; ".join(warnings) if warnings else None,
        ],
    )


def load(df: pl.DataFrame, source_file: str, validation_result) -> None:
    """
    Main entry point. Only call this after validate() has passed —
    this function does not re-validate, it trusts its caller.
    """
    conn = get_connection()
    try:
        ensure_tables_exist(conn)

        if not validation_result.passed:
            record_load_status(
                conn,
                source_file,
                status="failed",
                row_count=validation_result.row_count,
                errors=validation_result.errors,
                warnings=validation_result.warnings,
            )
            raise ValueError(f"Validation failed for {source_file}, load aborted")

        delete_existing_rows(conn, source_file)
        row_count = insert_rows(conn, df, source_file)

        record_load_status(
            conn,
            source_file,
            status="success",
            row_count=row_count,
            warnings=validation_result.warnings,
        )
        print(f"Loaded {row_count} rows from {source_file} into database")

        # Sanity check: confirm the rows are actually queryable before returning
        check = conn.execute(
            f"SELECT COUNT(*) FROM {TRIPS_TABLE} WHERE source_file = ?",
            [source_file],
        ).fetchone()[0]
        print(f"Verified {check} rows present in {TRIPS_TABLE} for {source_file}")

    except duckdb.Error as e:
        record_load_status(
            conn,
            source_file,
            status="failed",
            row_count=0,
            errors=[str(e)],
        )
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    from pathlib import Path

    from transform import transform_data
    from validate import validate

    csv_folder = Path(RAW_CSV_DIR)
    for file in csv_folder.rglob("*.csv"):
        df = pl.read_csv(file)
        transformed_data = transform_data(df)
        validation_result = validate(transformed_data)

        load(transformed_data, file.name, validation_result)
