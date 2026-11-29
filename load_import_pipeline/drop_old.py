"""Drop dated staging tables from the cloud_fide_elo MotherDuck database."""

from __future__ import annotations

import os
from urllib.parse import quote

import duckdb
from dotenv import load_dotenv

DATABASE = "cloud_fide_elo"
TABLE_PATTERN = r"^staging_[0-9]{2}_[a-z]{3}$"


def open_connection() -> duckdb.DuckDBPyConnection:
    token = os.getenv("MOTHERDUCK_TOKEN")
    if not token:
        raise RuntimeError("MOTHERDUCK_TOKEN is required")
    return duckdb.connect(f"md:{DATABASE}?motherduck_token={quote(token)}")


def quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def drop_old_tables(conn: duckdb.DuckDBPyConnection) -> list[str]:
    tables = conn.execute(
        """
        select table_schema, table_name
        from information_schema.tables
        where regexp_matches(table_name, ?, 'i')
        order by table_schema, table_name
        """,
        [TABLE_PATTERN],
    ).fetchall()

    dropped_tables = []
    for schema, table in tables:
        qualified_name = f"{quote_identifier(schema)}.{quote_identifier(table)}"
        conn.execute(f"drop table {qualified_name}")
        dropped_tables.append(f"{schema}.{table}")
    return dropped_tables


def main() -> None:
    load_dotenv()
    with open_connection() as conn:
        dropped_tables = drop_old_tables(conn)
        print(dropped_tables)
    for table in dropped_tables:
        print(f"Dropped {table}")
    print(f"Dropped {len(dropped_tables)} table(s)")


if __name__ == "__main__":
    main()
