import json

import sqlglot
from sqlglot import exp

from app.config import logger
from app.retrieval.llm_client import LLMUnavailableError, generate_text
from app.retrieval.sql_search import execute_readonly_query, get_connection


class SQLGenerationError(RuntimeError):
    """Raised when Text-to-SQL fails validation or execution."""


def get_database_schema():
    """Dynamically extract database tables, columns, primary keys, and foreign keys."""
    connection = get_connection()
    cursor = connection.cursor()
    schema = {}

    try:
        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = [row[0] for row in cursor.fetchall()]

        for table in tables:
            cursor.execute(f'PRAGMA table_info("{table}")')
            columns = [
                {
                    "column": col[1],
                    "type": col[2],
                    "primary_key": bool(col[5]),
                }
                for col in cursor.fetchall()
            ]

            cursor.execute(f'PRAGMA foreign_key_list("{table}")')
            foreign_keys = [
                {
                    "from": fk[3],
                    "to_table": fk[2],
                    "to_column": fk[4],
                }
                for fk in cursor.fetchall()
            ]

            schema[table] = {
                "columns": columns,
                "foreign_keys": foreign_keys,
            }
    finally:
        connection.close()

    return schema


def get_database_value_context():
    categorical_columns = {
        "status",
        "tier",
        "severity",
        "kyc_status",
        "role",
        "department",
        "item_type",
    }
    context = {}
    conn = get_connection()
    try:
        cursor = conn.cursor()
        tables = cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
        """).fetchall()

        for table_row in tables:
            table = table_row[0]
            columns = cursor.execute(f'PRAGMA table_info("{table}")').fetchall()
            for column in columns:
                column_name = column[1]
                if column_name.lower() not in categorical_columns:
                    continue
                values = cursor.execute(
                    f'''
                    SELECT DISTINCT "{column_name}"
                    FROM "{table}"
                    WHERE "{column_name}" IS NOT NULL
                    LIMIT 50
                    '''
                ).fetchall()
                context[f"{table}.{column_name}"] = [row[0] for row in values]
        return context
    finally:
        conn.close()


def validate_sql(sql: str) -> bool:
    """Parse SQL and allow exactly one SELECT statement."""
    try:
        statements = sqlglot.parse(sql, read="sqlite")
        if len(statements) != 1 or statements[0] is None:
            raise ValueError("Exactly one SQL statement is required")

        parsed = statements[0]
        if not isinstance(parsed, exp.Select):
            raise ValueError("Only SELECT queries are permitted")

        if parsed.find(exp.Into):
            raise ValueError("SELECT INTO is not permitted")
    except sqlglot.errors.ParseError as error:
        raise ValueError(f"Invalid SQL syntax: {error}") from error

    return True


def generate_sql(question: str, error_feedback: str | None = None) -> dict:
    """Convert natural language into a read-only SQLite SELECT query using Gemini."""
    value_context = get_database_value_context()
    schema = get_database_schema()

    feedback_block = (
        f"\nPREVIOUS ATTEMPT ERROR (fix this):\n{error_feedback}\n"
        if error_feedback
        else ""
    )

    prompt = f"""
You are an expert SQLite SQL query generator for Media Wave Interactive Pvt. Ltd.

Convert the user's question into a single valid SQLite SELECT query.

DATABASE SCHEMA:
{json.dumps(schema, indent=2)}

ACTUAL DATABASE VALUES:
{json.dumps(value_context, indent=2)}

RULES:
1. Generate only SQLite-compatible SQL.
2. Generate exactly one SELECT query.
3. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, PRAGMA, or ATTACH.
4. Use only tables and columns present in the schema.
5. Use exact stored string values from ACTUAL DATABASE VALUES.
6. Monetary values are stored in INR; timestamps are UTC ISO-8601 strings.
7. Reporting period: 2026-07-01T00:00:00Z to 2026-11-25T23:59:59Z.
8. Include primary keys (e.g., payout_id, creator_id, emp_id, txn_id, incident_id, strike_id, override_id, agency_id) in SELECT when listing entity rows so records can be cited.
9. Use LEFT JOIN when entities with zero matching child rows should be included; use COALESCE on aggregates.
{feedback_block}
USER QUESTION:
{question}

Return JSON only:
{{
    "sql": "SELECT ...",
    "explanation": "Short explanation of the query"
}}
"""

    text = generate_text(
        prompt,
        temperature=0.1,
        response_mime_type="application/json",
    )
    result = json.loads(text)
    sql = (result.get("sql") or "").strip()
    if not sql:
        raise ValueError("Gemini did not generate SQL")

    return {
        "sql": sql,
        "explanation": str(result.get("explanation", "")).strip(),
    }


def ask_database(question: str, max_attempts: int = 2) -> dict:
    """Complete Text-to-SQL workflow with 1 error-feedback retry."""
    last_error = None
    error_feedback = None

    for attempt in range(1, max_attempts + 1):
        try:
            generated = generate_sql(question, error_feedback=error_feedback)
            sql = generated["sql"]
            validate_sql(sql)
            result = execute_readonly_query(sql)
            logger.info("Executed SQL (attempt %d, rows=%d): %s", attempt, result["row_count"], sql)
            return {
                "question": question,
                "sql": sql,
                "explanation": generated["explanation"],
                "result": result,
            }
        except LLMUnavailableError:
            raise
        except Exception as exc:
            last_error = exc
            error_feedback = str(exc)
            logger.warning("SQL attempt %d failed: %s", attempt, exc)

    raise SQLGenerationError(f"Could not execute valid SQL query: {last_error}") from last_error
