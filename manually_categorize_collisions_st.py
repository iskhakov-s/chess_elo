"""Streamlit app for manually reviewing AI-classified name collisions."""

import os
from pathlib import Path
from urllib.parse import quote

import duckdb
import streamlit as st
import streamlit.components.v1 as components

from dotenv import load_dotenv

load_dotenv()


OUTPUT_TABLE = "ai_categorized_collisions"
DEFAULT_DATABASE = "cloud_fide_elo"
BATCH_SIZE = 25
keyboard_shortcuts = components.declare_component(
    "keyboard_shortcuts",
    path=str(Path(__file__).parent / "keyboard_shortcuts"),
)


def open_connection() -> duckdb.DuckDBPyConnection:
    token = os.getenv("MOTHERDUCK_TOKEN")
    if not token:
        raise RuntimeError("MOTHERDUCK_TOKEN is required")

    database = os.getenv("MOTHERDUCK_DATABASE", DEFAULT_DATABASE).removeprefix("md:")
    return duckdb.connect(f"md:{database}?motherduck_token={quote(token)}")


def ensure_manual_column(conn: duckdb.DuckDBPyConnection) -> None:
    columns = conn.execute(f"describe {OUTPUT_TABLE}").fetchall()
    manual_column = next(
        (column for column in columns if column[0] == "same_person_manual"),
        None,
    )
    if manual_column is None:
        conn.execute(
            f"alter table {OUTPUT_TABLE} add column same_person_manual tinyint"
        )
    elif str(manual_column[1]).upper() == "BOOLEAN":
        conn.execute(f"""
            alter table {OUTPUT_TABLE}
            alter column same_person_manual set data type tinyint
            using case
                when same_person_manual is null then null
                when same_person_manual then 1
                else 0
            end
            """)


def get_pending_rows(conn: duckdb.DuckDBPyConnection, limit: int):
    return conn.execute(
        f"""
		select id, name, period, prev_name, prev_period,
			   same_person, classification_reason, classifier_model
		from {OUTPUT_TABLE}
		where same_person_manual is null
		order by period, id, name, prev_name
        limit ?
        """,
        [limit],
    ).fetchall()


def save_decision(conn: duckdb.DuckDBPyConnection, row, decision: int) -> None:
    conn.execute(
        f"""
		update {OUTPUT_TABLE}
		set same_person_manual = ?
		where id = ?
		  and name = ?
		  and period = ?
		  and prev_name = ?
		  and prev_period = ?
		""",
        [decision, row[0], row[1], row[2], row[3], row[4]],
    )
    conn.commit()


def run() -> None:
    st.set_page_config(page_title="Review name collisions")
    st.title("Review name collisions")

    if "review_buffer" not in st.session_state:
        st.session_state.review_buffer = []
        st.session_state.review_position = 0
        st.session_state.view_nonce = 0
    if "review_categories" not in st.session_state:
        st.session_state.review_categories = {}

    try:
        conn = open_connection()
    except RuntimeError as error:
        st.error(str(error))
        st.stop()

    try:
        ensure_manual_column(conn)
        if st.session_state.review_position >= len(st.session_state.review_buffer):
            st.session_state.review_buffer.extend(get_pending_rows(conn, BATCH_SIZE))

        row = None
        if st.session_state.review_position < len(st.session_state.review_buffer):
            row = st.session_state.review_buffer[st.session_state.review_position]
        remaining = conn.execute(
            f"select count(*) from {OUTPUT_TABLE} where same_person_manual is null"
        ).fetchone()[0]
        reviewed = conn.execute(
            f"select count(*) from {OUTPUT_TABLE} where same_person_manual is not null"
        ).fetchone()[0]

        st.caption(
            f"{remaining} remaining | {reviewed} reviewed | "
            f"buffered {len(st.session_state.review_buffer)}"
        )
        if row is None:
            st.success("All AI-categorized collisions have been reviewed.")
            return

        if st.button(
            "Previous row",
            disabled=st.session_state.review_position == 0,
            use_container_width=True,
        ):
            st.session_state.review_position -= 1
            st.session_state.view_nonce += 1
            st.rerun()

        st.table(
            [
                {"Record": "Current", "Name": row[1], "Period": row[2]},
                {"Record": "Previous", "Name": row[3], "Period": row[4]},
            ]
        )
        months_difference = abs(
            (row[2].year - row[4].year) * 12 + row[2].month - row[4].month
        )
        difference_text = f"Difference between periods: {months_difference} months"
        if months_difference > 24:
            st.warning(difference_text)
        else:
            st.caption(difference_text)
        st.write(f"AI decision: **{'Yes' if row[5] else 'No'}**")
        if row[6]:
            st.write(f"AI reason: {row[6]}")
        if row[7]:
            st.caption(f"Model: {row[7]}")

        shortcut = keyboard_shortcuts(
            key=f"keyboard_{st.session_state.review_position}_{st.session_state.view_nonce}",
            default=None,
        )
        if shortcut == "back":
            if st.session_state.review_position > 0:
                st.session_state.review_position -= 1
                st.session_state.view_nonce += 1
                st.rerun()

        decision = {"yes": 1, "no": 0, "later": 2}.get(shortcut)

        yes, no, later = st.columns(3)
        if yes.button("Yes, same person", type="primary", use_container_width=True):
            decision = 1
        elif no.button("No, different people", use_container_width=True):
            decision = 0
        elif later.button("Further review later", use_container_width=True):
            decision = 2

        if decision is not None:
            save_decision(conn, row, decision)
            st.session_state.review_categories[st.session_state.review_position] = (
                decision
            )
            st.session_state.review_position += 1
            st.session_state.view_nonce += 1
            st.rerun()

        if st.session_state.review_position > 0:
            previous_decision = st.session_state.review_categories.get(
                st.session_state.review_position - 1
            )
            previous_labels = {
                0: ("Previous row: No, different people", st.error),
                1: ("Previous row: Yes, same person", st.success),
                2: ("Previous row: Further review later", st.warning),
            }
            if previous_decision in previous_labels:
                label, display_status = previous_labels[previous_decision]
                display_status(label)
    finally:
        conn.close()


if __name__ == "__main__":
    run()
