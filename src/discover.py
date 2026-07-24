from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BUCKET_URL = "https://s3.amazonaws.com/tripdata/index.html"


def list_bucket_files():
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
            print(href)
            csv_download_links.append(href)

    return csv_download_links


if __name__ == "__main__":
    list_bucket_files()
