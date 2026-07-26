import os

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from utils import extract_filename_from_url

BUCKET_URL = "https://s3.amazonaws.com/tripdata/index.html"
ZIP_DOWNLOAD_PATH = "data/zip"


def list_bucket_files():
    print(f"Listing files from {BUCKET_URL}... \n")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(BUCKET_URL)

        page.wait_for_selector("a")
        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")

    csv_download_links = []
    for links in soup.find_all("a", href=True):
        href = links.get("href")
        if href.endswith(".zip") and "JC-2026" in href:
            csv_download_links.append(href)

    print(f"Found {len(csv_download_links)} files in the bucket. \n")
    return csv_download_links


def filter_existing_files(links):
    print("Filtering existing files... \n")
    existing_files = []
    for file in os.listdir(ZIP_DOWNLOAD_PATH):
        if file.endswith(".zip"):
            existing_files.append(file.replace(".zip", ""))

    filtered_links = [
        link for link in links if extract_filename_from_url(link) not in existing_files
    ]

    print(f"New files: {len(filtered_links)} \n")

    return filtered_links


def fetch_new_files():
    return filter_existing_files(list_bucket_files())


if __name__ == "__main__":
    # list_bucket_files()
    print(filter_existing_files(list_bucket_files()))
