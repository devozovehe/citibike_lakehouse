"""
validate.py
Data quality checks run after transform, before load. A failed
validation should block the load and mark the file as failed in
the state table rather than loading questionable data.
"""

from dataclasses import dataclass, field

import polars as pl

from config import RAW_CSV_DIR

# Expected row count range for a single monthly Citi Bike file.
# Wide bounds — this is a sanity check, not a precise expectation.
MIN_EXPECTED_ROWS = 50_000
MAX_EXPECTED_ROWS = 5_000_000

REQUIRED_NON_NULL = [
    "ride_id",
    "started_at",
    "ended_at",
    "start_station_id",
    "end_station_id",
    "member_casual",
]

MAX_TRIP_DURATION_SECONDS = 24 * 60 * 60  # 24 hours


@dataclass
class ValidationResult:
    passed: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    row_count: int = 0


def check_row_count(df: pl.DataFrame, result: ValidationResult) -> None:
    n = df.height
    result.row_count = n
    if n == 0:
        result.errors.append("File has zero rows")
    elif n < MIN_EXPECTED_ROWS:
        result.warnings.append(
            f"Row count {n} is below expected minimum of {MIN_EXPECTED_ROWS}"
        )
    elif n > MAX_EXPECTED_ROWS:
        result.warnings.append(
            f"Row count {n} exceeeds expected maximum of {MAX_EXPECTED_ROWS}"
        )


def check_required_nulls(df: pl.DataFrame, result: ValidationResult) -> None:
    for col in REQUIRED_NON_NULL:
        null_count = df[col].null_count()
        if null_count > 0:
            pct = null_count / df.height
            msg = f"{col}: {null_count} nulls ({pct:.2%})"
            if pct > 0.01:
                result.errors.append(f"Too many nulls in {msg}")
            else:
                result.warnings.apped(f"Some nulls in {msg}")


def check_timestamp_order(df: pl.DataFrame, result: ValidationResult) -> None:
    bad = df.filter(pl.col("ended_at") <= pl.col("started_at"))
    if bad.height > 0:
        pct = bad.height / df.height
        msg = f"{bad.height} rows ({pct:.2%}) have ended_at <= started_at"
        if pct > 0.01:
            result.errors.append(msg)
        else:
            result.warnings.append(msg)


def check_trip_duration(df: pl.DataFrame, result: ValidationResult) -> None:
    negative = df.filter(pl.col("trip_duration_seconds") < 0)
    if negative.height > 0:
        result.errors.append(f"{negative.height} rows have negative trip duration")

    too_long = df.filter(pl.col("trip_duration_seconds") > MAX_TRIP_DURATION_SECONDS)
    if too_long.height > 0:
        pct = too_long.height / df.height
        msg = f"{too_long.height} rows ({pct:.2%}) exceed 24hr trip duration"
        # Long trips happen (lost/stolen bikes) — warning, not a hard fail
        result.warnings.append(msg)


def check_duplicate_ride_ids(df: pl.DataFrame, result: ValidationResult) -> None:
    duplicates = df.height - df["ride_id"].n_unique()
    if duplicates > 0:
        pct = duplicates / df.height
        msg = f"{duplicates} duplicate ride_id(s) ({pct:.2%})"
        if pct > 0.01:
            result.errors.append(msg)
        else:
            result.warnings.append(msg)


def validate(df: pl.DataFrame) -> ValidationResult:
    """Run all checks, return a single result object."""
    result = ValidationResult(passed=True)

    check_row_count(df, result)
    check_required_nulls(df, result)
    check_timestamp_order(df, result)
    check_trip_duration(df, result)
    check_duplicate_ride_ids(df, result)

    result.passed = len(result.errors) == 0
    return result


if __name__ == "__main__":
    import sys

    from transform import transform_data

    df = pl.read_csv(
        f"{RAW_CSV_DIR}/JC-202606-citibike-tripdata.csv",
        infer_schema_length=10000,
        null_values=[
            "NULL",
            "null",
            "",
        ],
    )
    transformed = transform_data(df)
    result = validate(transformed)

    print(f"Row count: {result.row_count}")
    print(f"Passed: {result.passed}")

    if result.warnings:
        print("\nWarnings:")
        for w in result.warnings:
            print(f"  - {w}")

    if result.errors:
        print("\nErrors:")
        for e in result.errors:
            print(f"  - {e}")
        sys.exit(1)
