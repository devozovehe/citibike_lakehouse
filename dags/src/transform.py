import polars as pl

COLUMN_NAMES = [
    "ride_id",
    "rideable_type",
    "started_at",
    "ended_at",
    "start_station_name",
    "start_station_id",
    "end_station_name",
    "end_station_id",
    "start_lat",
    "start_lng",
    "end_lat",
    "end_lng",
    "member_casual",
    "trip_duration_seconds",
]

REQUIRED_COLUMNS = [
    "ride_id",
    "started_at",
    "ended_at",
    "start_station_id",
    "end_station_id",
    "member_casual",
]


def normalise_columns(df: pl.DataFrame) -> pl.DataFrame:
    """Remove whitespaces and convert to lowercase for consistency."""
    return df.with_columns(
        [
            pl.col(c).cast(pl.String).str.strip_chars().str.to_lowercase()
            for c in df.columns
        ]
    )


def cast_types(df: pl.DataFrame) -> pl.DataFrame:
    """Cast columns to correct types, coercing bad values to null
    rather than raising, so a handful of bad rows don't kill the load."""

    df = df.with_columns(
        [
            pl.col("ride_id").cast(pl.Utf8),
            pl.col("rideable_type").cast(pl.Utf8),
            pl.col("started_at").str.to_datetime(strict=False),
            pl.col("ended_at").str.to_datetime(strict=False),
            pl.col("start_station_name").cast(pl.Utf8, strict=False),
            pl.col("start_station_id").cast(pl.Utf8, strict=False),
            pl.col("end_station_name").cast(pl.Utf8, strict=False),
            pl.col("end_station_id").cast(pl.Utf8, strict=False),
            pl.col("start_lat").cast(pl.Float64, strict=False),
            pl.col("start_lng").cast(pl.Float64, strict=False),
            pl.col("end_lat").cast(pl.Float64, strict=False),
            pl.col("end_lng").cast(pl.Float64, strict=False),
            pl.col("member_casual").cast(pl.Utf8).str.to_lowercase(),
        ]
    )
    return df


def add_derived_columns(df: pl.DataFrame) -> pl.DataFrame:
    """Adds derived columns to a Polars DataFrame."""
    df = df.with_columns(
        (pl.col("ended_at") - pl.col("started_at"))
        .dt.total_seconds()
        .alias("trip_duration_seconds")
    )

    return df


def drop_incomplete_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Drop rows missing anything we consider non-negotiable.
    Log the count so silent data loss is at least visible."""
    before = df.height
    df = df.drop_nulls(subset=REQUIRED_COLUMNS)
    dropped = before - df.height
    if dropped > 0:
        print(
            f"Dropped {dropped} rows missing required fields "
            f"({dropped / before:.2%} of file)"
        )
    return df


def transform_data(df: pl.DataFrame) -> pl.DataFrame:
    """Main entry point: normalize, cast, derive, clean."""
    df = normalise_columns(df)
    df = cast_types(df)
    df = add_derived_columns(df)
    df = drop_incomplete_rows(df)

    # Ensure columns remain the same across different sources
    for col in COLUMN_NAMES:
        if col not in df.columns:
            df[col] = None

    return df[COLUMN_NAMES]


if __name__ == "__main__":
    from pathlib import Path

    csv_path = (
        f"{Path(__file__).parent.parent}/data/csv/JC-202606-citibike-tripdata.csv"
    )
    df = pl.read_csv(csv_path)
    result = transform_data(df)
    print(f"Transformed {len(result)} rows from {csv_path}")
    print(f"Data Shape: {result.shape}")
    print(result.head())
