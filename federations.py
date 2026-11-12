# import iso3166_2 as iso2
import csv
import json
import os
import pycountry
from urllib.parse import quote
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import duckdb

country_codes_path = os.path.join("chess_elo_dbt", "seeds", "country_codes.csv")


def find_federations_missing_from_country_codes() -> list[str]:
    """Return distinct federation codes in MotherDuck absent from the seed CSV."""
    token = os.getenv("MOTHERDUCK_TOKEN")
    if not token:
        raise RuntimeError("MOTHERDUCK_TOKEN is required")

    with duckdb.connect(
        f"md:cloud_fide_elo?motherduck_token={quote(token)}"
    ) as connection:
        fed_codes = {
            row[0].strip().upper()
            for row in connection.execute(
                """
                select distinct trim(cast(fed as varchar))
                from stg_union
                where fed is not null and trim(cast(fed as varchar)) <> ''
                """
            ).fetchall()
        }

    with open(country_codes_path, newline="", encoding="utf-8") as country_codes_file:
        country_codes = {
            row["Code"].strip().upper()
            for row in csv.DictReader(country_codes_file)
            if row.get("Code")
        }

    return sorted(fed_codes - country_codes)


def first_pass():
    with open(country_codes_path, newline="", encoding="utf-8") as country_codes_file:
        reader = csv.DictReader(country_codes_file)
        fieldnames = reader.fieldnames or []
        if "ISO_Code" not in fieldnames:
            fieldnames.append("ISO_Code")

        rows = list(reader)

    for row in rows:
        country = pycountry.countries.get(name=row["Country"])
        row["ISO_Code"] = country.alpha_2 if country is not None else "XX"

    with open(country_codes_path, "w", newline="", encoding="utf-8") as country_codes_file:
        writer = csv.DictWriter(country_codes_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def check_alpha3_codes():
    with open(country_codes_path, newline="", encoding="utf-8") as country_codes_file:
        for row in csv.DictReader(country_codes_file):
            country = pycountry.countries.get(alpha_3=row["Code"])
            if country is None:
                print(row["Country"])


def find_flag_urls():
    placeholder_url = "https://flagcdn.com/w320/xx.png"

    with open(country_codes_path, newline="", encoding="utf-8") as country_codes_file:
        reader = csv.DictReader(country_codes_file)
        fieldnames = reader.fieldnames or []
        if "URL" not in fieldnames:
            fieldnames.append("URL")
        rows = list(reader)

    for row in rows:
        iso_code = row["ISO_Code"].strip().lower()
        flag_url = f"https://flagcdn.com/w320/{iso_code}.png"
        row["URL"] = placeholder_url
        request = Request(flag_url, method="HEAD")

        try:
            with urlopen(request, timeout=10) as response:
                if response.status == 200:
                    row["URL"] = flag_url
                else:
                    print(
                        f"Failed to access flag for {row['Country']} "
                        f"({flag_url}): HTTP {response.status}"
                    )
        except (HTTPError, URLError, TimeoutError) as error:
            print(f"Failed to access flag for {row['Country']} " f"({flag_url}): {error}")

    with open(country_codes_path, "w", newline="", encoding="utf-8") as country_codes_file:
        writer = csv.DictWriter(country_codes_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# def fuzzy_search():
#     with open(country_codes_path, newline="", encoding="utf-8") as country_codes_file:
#         reader = csv.DictReader(country_codes_file)
#         for row in reader:
#             if row["ISO_Code"]!="XX":
#                 continue
#             # print(row)
#             try:
#                 country = pycountry.countries.search_fuzzy(row["Country"])
#             except LookupError:
#                 continue
#             print(f"Country: {row['Country']}, ISO_Code: {row['ISO_Code']}")
#             print(f"Fuzzy match: {country[0].name}, ISO_Code: {country[0].alpha_2}")

if __name__ == "__main__":
    find_federations_missing_from_country_codes()
