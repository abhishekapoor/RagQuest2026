
import sqlite3
from pathlib import Path
from collections import defaultdict


# Project root: RagQuest/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "mwi_dataset"
    / "database"
    / "mwi_enterprise.db"
)


def get_connection():
    """Create a read-only SQLite connection."""

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    # Open database in read-only mode
    connection = sqlite3.connect(
        f"{DB_PATH.as_uri()}?mode=ro",
        uri=True
    )

    connection.row_factory = sqlite3.Row
    return connection


def get_tables(cursor):
    """Discover all database tables."""

    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)

    return [row["name"] for row in cursor.fetchall()]


def get_table_schema(cursor, table):
    """Extract columns and primary keys."""

    cursor.execute(f'PRAGMA table_info("{table}")')

    columns = cursor.fetchall()

    schema = []

    for col in columns:
        schema.append({
            "name": col["name"],
            "type": col["type"],
            "not_null": bool(col["notnull"]),
            "primary_key": bool(col["pk"])
        })

    return schema


def get_foreign_keys(cursor, table):
    """Extract foreign-key relationships."""

    cursor.execute(
        f'PRAGMA foreign_key_list("{table}")'
    )

    return [
        {
            "referenced_table": row["table"],
            "source_column": row["from"],
            "target_column": row["to"]
        }
        for row in cursor.fetchall()
    ]


def get_row_count(cursor, table):
    """Count records in a table."""

    cursor.execute(
        f'SELECT COUNT(*) AS total FROM "{table}"'
    )

    return cursor.fetchone()["total"]


def get_date_ranges(cursor, table, schema):
    """Find date ranges for timestamp-like columns."""

    ranges = {}

    date_columns = [
        col["name"]
        for col in schema
        if col["name"].lower().endswith(
            ("_at", "_date", "_time", "_timestamp")
        )
    ]

    for column in date_columns:
        cursor.execute(
            f'''
            SELECT
                MIN("{column}") AS min_date,
                MAX("{column}") AS max_date
            FROM "{table}"
            WHERE "{column}" IS NOT NULL
            '''
        )

        result = cursor.fetchone()

        ranges[column] = {
            "min": result["min_date"],
            "max": result["max_date"]
        }

    return ranges


def inspect_database():

    connection = get_connection()
    cursor = connection.cursor()

    try:
        tables = get_tables(cursor)

        total_records = 0

        print("\n========== MWI DATABASE INSPECTION ==========\n")

        for table in tables:

            schema = get_table_schema(cursor, table)
            foreign_keys = get_foreign_keys(cursor, table)
            row_count = get_row_count(cursor, table)
            date_ranges = get_date_ranges(
                cursor, table, schema
            )

            total_records += row_count

            print(f"\nTABLE: {table}")
            print(f"RECORDS: {row_count}")

            print("\nCOLUMNS:")

            for col in schema:
                print(
                    f"  {col['name']} "
                    f"({col['type']})"
                    f"{' [PK]' if col['primary_key'] else ''}"
                )

            print("\nFOREIGN KEYS:")

            if foreign_keys:
                for fk in foreign_keys:
                    print(
                        f"  {fk['source_column']} -> "
                        f"{fk['referenced_table']}."
                        f"{fk['target_column']}"
                    )
            else:
                print("  No foreign keys")

            if date_ranges:
                print("\nDATE RANGES:")

                for column, values in date_ranges.items():
                    print(
                        f"  {column}: "
                        f"{values['min']} -> {values['max']}"
                    )

            print("-" * 55)

        print("\n========== SUMMARY ==========")
        print(f"Total tables: {len(tables)}")
        print(f"Total records: {total_records}")

    finally:
        connection.close()


if __name__ == "__main__":
    inspect_database()
