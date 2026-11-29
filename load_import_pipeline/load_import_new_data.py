import csv
import datetime
import os
import re
import zipfile

import requests

import import_pipeline.helper as helper

MONTHS = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
DOWNLOAD_DIR = "fide_historical_ratings_zip"
EXTRACT_DIR = helper.SRC_DIR
MONTHS_CSV = os.path.join("logs", "months_with_data.csv")
FIELDNAMES = [
    "csv_name",
    "src_name",
    "year_2",
    "month_3",
    "year_4",
    "month_2",
    "num_rows",
]


def scrape(table_data: list[dict[str, str]]) -> list[str]:
    """downloads and unzips every monthly standard rating list since 2025 that isn't in months_with_data.csv"""
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    existing_months = {(row["year"], row["month"].lower()) for row in table_data}
    today = datetime.date.today()
    new_zips = []

    session = requests.Session()

    for year in range(2025, today.year + 1):
        yy = str(year)[-2:]

        for month_num, month in enumerate(MONTHS, start=1):
            if (year, month_num) > (today.year, today.month):
                break
            if (yy, month) in existing_months:
                continue

            url = f"https://ratings.fide.com/download/standard_{month}{yy}frl.zip"
            filename = url.split("/")[-1]
            local_path = os.path.join(DOWNLOAD_DIR, filename)

            # Skip the download if the zip exists but was never added to the csv
            if os.path.exists(local_path):
                print(f"[SKIP] {filename} already exists locally.")
                new_zips.append(local_path)
                continue

            print(f"Checking: {url} ...", end=" ")

            try:
                with session.get(url, stream=True) as r:
                    if r.status_code == 200:
                        print("FOUND! Downloading...")
                        with open(local_path, "wb") as f:
                            for chunk in r.iter_content(chunk_size=8192):
                                f.write(chunk)
                        new_zips.append(local_path)
                    elif r.status_code == 404:
                        print("Not Found (404) - Skipping.")
                    else:
                        print(f"Failed with status code: {r.status_code}")

            except requests.exceptions.RequestException as e:
                print(f"Connection error: {e}")

    for zip_path in new_zips:
        print(f"Extracting {os.path.basename(zip_path)}...")
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(EXTRACT_DIR)

    return new_zips


def count_rows(path: str) -> int:
    """number of non-blank lines, excluding the header"""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return sum(1 for line in f if line.strip()) - 1


def update_months_csv(table_data: list[dict[str, str]]) -> None:
    """recreates months_with_data.csv, keeping existing rows and adding new months found in EXTRACT_DIR"""
    rows = [
        {
            "csv_name": row["csv_name"],
            "src_name": row["src_name"],
            "year_2": row["year"],
            "month_3": row["month"],
            "year_4": row["year4"],
            "month_2": row["month_digits"],
            "num_rows": row["num_rows"],
        }
        for row in table_data
    ]
    existing_months = {(row["year"], row["month"].upper()) for row in table_data}

    # (yy, MON) -> source filename; the longest name wins (e.g. standard_sep12frl.txt over sep12frl.txt)
    sources: dict[tuple[str, str], str] = {}
    for filename in os.listdir(EXTRACT_DIR):
        match = re.search(r"([a-z]{3})(\d{2})frl\.txt$", filename, re.IGNORECASE)
        if match is None or match.group(1).lower() not in MONTHS:
            continue
        key = (match.group(2), match.group(1).upper())
        if key in existing_months:
            continue
        if key not in sources or len(filename) > len(sources[key]):
            sources[key] = filename

    for (year2, month3), src_name in sources.items():
        csv_name = f"{month3}{year2}.csv"
        csv_path = os.path.join(helper.FIDE_CSV_DIR_2, csv_name)
        # New months have no reformatted csv yet, so count rows from the raw file
        count_path = (
            csv_path
            if os.path.exists(csv_path)
            else os.path.join(EXTRACT_DIR, src_name)
        )
        rows.append(
            {
                "csv_name": csv_name,
                "src_name": src_name,
                "year_2": year2,
                "month_3": month3,
                "year_4": f"20{year2}",
                "month_2": f"{helper.MONTH_STR2INT[month3.lower()]:02d}",
                "num_rows": count_rows(count_path),
            }
        )
    rows.sort(key=lambda row: (row["year_4"], row["month_2"]))

    with open(MONTHS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} months ({len(sources)} new) to {MONTHS_CSV}")


if __name__ == "__main__":
    table_data = helper.get_table_data()
    scrape(table_data)
    update_months_csv(table_data)
