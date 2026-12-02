
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "mwi_dataset"
    / "database"
    / "mwi_enterprise.db"
)

MAX_ROWS = 500


def get_connection():

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    connection = sqlite3.connect(
        f"{DB_PATH.as_uri()}?mode=ro",
        uri=True
    )

    connection.row_factory = sqlite3.Row

    return connection


def authorize_sql(action, arg1, arg2, db_name, trigger):

    # Only allow read operations.
    allowed_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE
    }

    if action in allowed_actions:
        return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


def execute_readonly_query(sql, params=()):

    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL query cannot be empty")

    normalized = sql.lstrip().upper()

    if not normalized.startswith(("SELECT", "WITH")):
        raise ValueError(
            "Only SELECT queries are allowed"
        )

    connection = get_connection()

    try:

        # Restrict SQLite operations at database level.
        connection.set_authorizer(authorize_sql)

        cursor = connection.cursor()

        cursor.execute(sql, params)

        # Fetch one extra row to detect truncation.
        rows = cursor.fetchmany(MAX_ROWS + 1)

        truncated = len(rows) > MAX_ROWS

        rows = rows[:MAX_ROWS]

        return {
            "columns": [
                description[0]
                for description in cursor.description
            ],
            "rows": [
                dict(row) for row in rows
            ],
            "row_count": len(rows),
            "truncated": truncated
        }

    finally:
        connection.close()


if __name__ == "__main__":

    query = """
        SELECT
            tier,
            COUNT(*) AS creator_count
        FROM creators
        GROUP BY tier
        ORDER BY creator_count DESC
    """

    result = execute_readonly_query(query)

    print("\nSQL QUERY RESULT\n")

    print("Columns:", result["columns"])

    for row in result["rows"]:
        print(row)

    print("\nTotal rows:", result["row_count"])
