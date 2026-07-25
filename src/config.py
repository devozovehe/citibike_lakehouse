"""
config.py
Central place for file paths, DB connection settings, and pipeline
constants. Import from here instead of hardcoding paths in each script.
"""

from pathlib import Path

# ---- Project root ----
PROJECT_ROOT = Path(__file__).resolve().parent

# ---- Data directories ----
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_ZIP_DIR = RAW_DIR / "zips"
RAW_CSV_DIR = RAW_DIR / "csv"

# Create directories if they don't exist yet
for d in [RAW_ZIP_DIR, RAW_CSV_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ---- Source ----
BUCKET_BASE_URL = "https://s3.amazonaws.com/tripdata/"

# ---- Validation thresholds ----
MIN_EXPECTED_ROWS = 50_000
MAX_EXPECTED_ROWS = 5_000_000
MAX_TRIP_DURATION_SECONDS = 24 * 60 * 60
NULL_PCT_ERROR_THRESHOLD = 0.01
DUPLICATE_PCT_ERROR_THRESHOLD = 0.01
