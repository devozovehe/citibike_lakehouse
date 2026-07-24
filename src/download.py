import os
import re
import zipfile
from pathlib import Path

import requests

from utils import extract_filename_from_url

# import hashlib

BASE_PATH = Path(__file__).parent.parent
ZIP_DOWNLOAD_PATH = "data/zip"
CSV_DOWNLOAD_PATH = "data/csv"
CHUNK_SIZE = 1024 * 1024

os.makedirs(ZIP_DOWNLOAD_PATH, exist_ok=True)
os.makedirs(CSV_DOWNLOAD_PATH, exist_ok=True)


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

    filepath = os.path.join(BASE_PATH, ZIP_DOWNLOAD_PATH, f"{filename}.zip")

    print(f"Downloading file from {url} to {ZIP_DOWNLOAD_PATH}... \n")

    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        with open(filepath, "wb") as f:
            f.writelines(response.iter_content(chunk_size=CHUNK_SIZE))

    print(f"File downloaded and saved to {filepath} \n")
    return filepath


def extract_zip(zip_folder) -> list:
    """
    Extracts a ZIP file to the specified directory.

    Args:
        zip_path (str): The path to the ZIP file.
        extract_to (str): The directory where the contents should be extracted.
    """
    print(f"Extracting ZIP files from {zip_folder} to {CSV_DOWNLOAD_PATH}... \n")
    extracted = []

    folder = Path(zip_folder)
    if not folder.is_dir():
        raise ValueError(f"{zip_folder} is not a valid directory.")

    for file in folder.iterdir():
        if file.suffix.lower() == ".zip":
            zip_path = file

            print(f"Extracting {zip_path.name}... \n")
            with zipfile.ZipFile(zip_path, "r") as zf:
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
                    target_path = f"{CSV_DOWNLOAD_PATH}/{target_name}"

                    with zf.open(member) as source, open(target_path, "wb") as dest:
                        dest.write(source.read())

                    print(f"Extracted {target_name} to {CSV_DOWNLOAD_PATH}.")
                    extracted.append(target_path)

            if not extracted:
                raise ValueError(f"No CSV files found in zip {zip_path.name}")

            return extracted


if __name__ == "__main__":
    test_url = "https://s3.amazonaws.com/tripdata/JC-202606-citibike-tripdata.csv.zip"
    download_file(test_url)
    extract_zip(os.path.join(BASE_PATH, ZIP_DOWNLOAD_PATH))
