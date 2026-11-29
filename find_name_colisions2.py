"""Classify FIDE name collisions with DeepSeek."""

from __future__ import annotations

import json
import os
import time
from urllib.parse import quote

import duckdb
from openai import APIError, OpenAI
from dotenv import load_dotenv

load_dotenv()

SOURCE_TABLE = "stg_name_collisions"
OUTPUT_TABLE = "ai_categorized_collisions"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"
MOTHERDUCK_DATABASE = "cloud_fide_elo"
DEEPSEEK_MODEL = DEFAULT_MODEL
BATCH_SIZE = 100
MAX_RETRIES = 3
SYSTEM_PROMPT = """You compare two names that may refer to the same chess player.
Return JSON only, with exactly this structure:
{"results": [{"index": 0, "same_person2": true, "reason": "short explanation"}]}

Return exactly one result for every input pair, preserving each input index.

Set same_person2 to true when the names refer to the same person. 
Ignore differences caused by abbreviations or nicknames (Bob/Robert, R/Robert), 
general first name or last name changes, 
typos or misspellings (Jonathon/Jonathan), 
and name ordering (Last, First/First Last). 
Ignore differences based on regional nicknames and equivalents.
Set it to false ONLY when the evidence indicates different people.
If names look remotely similar classify them as the same.

Keep explanation simple, lowercase, and without punctuation. 
If the difference is abbreviation for example, say abbreviation.
If there are multiple reasons, separate with semi-colon. 
If the difference is ignored because of a regional reason, give brief details.
"""


def motherduck_connection(database: str) -> duckdb.DuckDBPyConnection:
    token = os.getenv("MOTHERDUCK_TOKEN")
    if not token:
        raise RuntimeError("MOTHERDUCK_TOKEN is required")
    database = database.removeprefix("md:")
    return duckdb.connect(f"md:{database}?motherduck_token={quote(token)}")


def classify_name_batch(
    pairs: list[tuple[int, str, str]],
    client: OpenAI,
    model: str,
    max_retries: int,
) -> dict[int, tuple[bool, str]]:
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": json.dumps(
                            [
                                {
                                    "index": index,
                                    "name": name,
                                    "prev_name": prev_name,
                                }
                                for index, name, prev_name in pairs
                            ]
                        ),
                    },
                ],
            )
            content = response.choices[0].message.content
            result = json.loads(content)
            results = result["results"]
            if not isinstance(results, list):
                raise ValueError("results must be a JSON array")

            expected_indices = {index for index, _, _ in pairs}
            classified = {}
            for item in results:
                index = item["index"]
                same_person = item["same_person"]
                if index not in expected_indices or index in classified:
                    raise ValueError(f"invalid or duplicate result index: {index}")
                if not isinstance(same_person, bool):
                    raise ValueError("same_person must be a JSON boolean")
                classified[index] = (same_person, str(item.get("reason", "")))
            if set(classified) != expected_indices:
                raise ValueError("DeepSeek did not return exactly one result per input")
            return classified
        except (
            APIError,
            IndexError,
            KeyError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
        ) as error:
            if attempt == max_retries - 1:
                raise RuntimeError(
                    "DeepSeek classification failed for a batch of "
                    f"{len(pairs)} name pairs"
                ) from error
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def create_output_table(conn: duckdb.DuckDBPyConnection) -> None:
    conn.sql(f"""
        create or replace table {OUTPUT_TABLE} as
        select *,
            cast(null as boolean) as same_person,
            cast(null as varchar) as classification_reason,
            cast(null as varchar) as classifier_model
        from {SOURCE_TABLE}
        where false
    """)


def run() -> None:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is required")

    client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL, timeout=120)
    conn = motherduck_connection(MOTHERDUCK_DATABASE)
    try:
        source_query = conn.execute(
            f"select * from {SOURCE_TABLE} where (not partial_match or similarity<0.5) and similarity<1 order by period, id"
        )
        columns = [column[0] for column in source_query.description]
        source = source_query.fetchall()
        name_index = columns.index("name")
        prev_name_index = columns.index("prev_name")
        create_output_table(conn)

        output_columns = columns + [
            "same_person",
            "classification_reason",
            "classifier_model",
        ]
        placeholders = ", ".join(["?"] * len(output_columns))
        for batch_start in range(0, len(source), BATCH_SIZE):
            batch_rows = source[batch_start : batch_start + BATCH_SIZE]
            pairs = [
                (batch_start + offset, str(row[name_index]), str(row[prev_name_index]))
                for offset, row in enumerate(batch_rows)
            ]
            classifications = classify_name_batch(
                pairs,
                client,
                DEEPSEEK_MODEL,
                MAX_RETRIES,
            )
            for offset, row in enumerate(batch_rows):
                same_person, reason = classifications[batch_start + offset]
                conn.execute(
                    f"insert into {OUTPUT_TABLE} ({', '.join(output_columns)}) values ({placeholders})",
                    list(row) + [same_person, reason, DEEPSEEK_MODEL],
                )
        conn.commit()
        print(f"Classified {len(source)} rows into {OUTPUT_TABLE} in MotherDuck.")
    finally:
        conn.close()


if __name__ == "__main__":
    run()
