import os
import re
import zipfile
from pathlib import Path

import requests

from config import CHUNK_SIZE, RAW_CSV_DIR, RAW_ZIP_DIR
from utils import extract_filename_from_url

os.makedirs(RAW_ZIP_DIR, exist_ok=True)
os.makedirs(RAW_CSV_DIR, exist_ok=True)


def download_file(url):
    """
    Downloads a file from the given URL and saves it to the specified directory.
    If the file already exists, it will not be downloaded again.

    Args:
        url (str): The URL of the file to download.
        download_dir (str): The directory where the file should be saved.
    """
    match = re.search(r"2026[0-9]{2}", url)

    if not match:
        raise ValueError(f"URL does not contain a valid date pattern: {url}")

    filename = extract_filename_from_url(url)

    filepath = os.path.join(RAW_ZIP_DIR, f"{filename}.zip")

    print(f"Downloading file from {url} to {RAW_ZIP_DIR}... \n")

    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        with open(filepath, "wb") as f:
            f.writelines(response.iter_content(chunk_size=CHUNK_SIZE))

    print(f"File downloaded and saved to {filepath} \n")
    return filepath


def extract_zip(filepath) -> list:
    """
    Extracts a ZIP file to the specified directory.

    Args:
        zip_path (str): The path to the ZIP file.
        extract_to (str): The directory where the contents should be extracted.
    """
    print(f"Extracting ZIP file {filepath} to {RAW_CSV_DIR}... \n")
    extracted = []

    file = Path(filepath)

    if not file.name.endswith(".zip"):
        raise ValueError(f"{RAW_ZIP_DIR} is not a valid zip file.")

    with zipfile.ZipFile(file, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            raise ValueError(f"Corrupt file in zip: {bad_file}")

        for member in zf.namelist():
            # Skip macOS metadata junk and directory entries
            if member.startswith("__MACOSX") or member.endswith("/"):
                continue
            if not member.lower().endswith(".csv"):
                continue

            target_name = f"{os.path.basename(member)}"
            target_path = f"{RAW_CSV_DIR}/{target_name}"

            with zf.open(member) as source, open(target_path, "wb") as dest:
                dest.write(source.read())

            print(f"Extracted {target_name} to {RAW_CSV_DIR}.")
            extracted.append(target_path)

    if not extracted:
        raise ValueError(f"No CSV files found in zip {file.name}")

    return extracted


def download_extract(url):
    filename = download_file(url)
    extract_zip(filename)


if __name__ == "__main__":
    test_url = "https://s3.amazonaws.com/tripdata/JC-202606-citibike-tripdata.csv.zip"
    download_extract(test_url)
