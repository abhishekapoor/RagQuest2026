import sqlite3

from app.config import MWI_DB_PATH

MAX_ROWS = 500


def get_connection():
    if not MWI_DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {MWI_DB_PATH}")

    connection = sqlite3.connect(
        f"{MWI_DB_PATH.as_uri()}?mode=ro",
        uri=True,
        timeout=15,
    )
    connection.row_factory = sqlite3.Row
    return connection


def authorize_sql(action, arg1, arg2, db_name, trigger):
    allowed_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
    }
    if action in allowed_actions:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute_readonly_query(sql: str, params: tuple = ()):
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL query cannot be empty")

    normalized = sql.lstrip().upper()
    if not normalized.startswith(("SELECT", "WITH")):
        raise ValueError("Only SELECT queries are allowed")

    connection = get_connection()
    try:
        connection.set_authorizer(authorize_sql)
        cursor = connection.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        truncated = len(rows) > MAX_ROWS
        rows = rows[:MAX_ROWS]

        columns = [d[0] for d in (cursor.description or [])]
        return {
            "columns": columns,
            "rows": [dict(row) for row in rows],
            "row_count": len(rows),
            "truncated": truncated,
        }
    finally:
        connection.close()
