from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from config import RAW_CSV_DIR
from discover import fetch_new_files
from download import download_extract
from load import load
from transform import transform_data
from validate import validate


@dataclass
class PipelineSummary:
    succeeded: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    warnings_by_file: dict = field(default_factory=dict)

    def print_summary(self) -> None:
        print("\n" + "=" * 50)
        print("PIPELINE RUN SUMMARY")
        print("=" * 50)
        print(f"Succeeded: {len(self.succeeded)}")
        print(f"Failed:    {len(self.failed)}")

        if self.succeeded:
            print("\nSucceeded files:")
            for f in self.succeeded:
                warns = self.warnings_by_file.get(f)
                suffix = f" ({len(warns)} warning(s))" if warns else ""
                print(f"  ✓ {f}{suffix}")

        if self.failed:
            print("\nFailed files:")
            for f in self.failed:
                print(f"  ✗ {f}")

        print("=" * 50)


def download_new_files():
    new_files = fetch_new_files()
    for file in new_files:
        download_extract(file)


def process_new_files(summary: PipelineSummary) -> None:
    csv_folder = Path(RAW_CSV_DIR)
    for file in csv_folder.iterdir():
        df = pl.read_csv(file)
        transformed_data = transform_data(df)
        validation_result = validate(transformed_data)

        if not validation_result.passed:
            print(f"  Validation FAILED for {file.name}:")
            for err in validation_result.errors:
                print(f"    - {err}")
            # load() will still record the failure in loaded_files
            load(
                transformed_data,
                source_file=file.name,
                validation_result=validation_result,
            )
            summary.failed.append(file.name)
            continue

        if validation_result.warnings:
            summary.warnings_by_file[file.name] = validation_result.warnings

        print(f"Loading {file.name}...")
        load(
            transformed_data, source_file=file.name, validation_result=validation_result
        )
        summary.succeeded.append(file.name)
        print("\n")


def run():
    pass


if __name__ == "__main__":
    import sys

    # download_new_files()
    summary = PipelineSummary()
    process_new_files(summary)
    # summary = run()
    # # Exit non-zero if anything failed, so Airflow/cron can detect it
    # sys.exit(1 if summary.failed else 0)
