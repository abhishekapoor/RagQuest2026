
import os
import json

from dotenv import load_dotenv
from google import genai
from google.genai import types
import sqlglot
from sqlglot import exp

from app.retrieval.sql_search import (
    get_connection,
    execute_readonly_query
)


# Load environment variables
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env")

client = genai.Client(api_key=API_KEY)



def get_database_schema():
    """
    Dynamically extract database tables,
    columns, primary keys and foreign keys.
    """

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

            # Get column information
            cursor.execute(
                f'PRAGMA table_info("{table}")'
            )

            column_rows = cursor.fetchall()

            columns = []

            for col in column_rows:
                columns.append({
                    "column": col[1],
                    "type": col[2],
                    "primary_key": bool(col[5])
                })

            # Get foreign-key information
            cursor.execute(
                f'PRAGMA foreign_key_list("{table}")'
            )

            fk_rows = cursor.fetchall()

            foreign_keys = []

            for fk in fk_rows:
                foreign_keys.append({
                    "from": fk[3],
                    "to_table": fk[2],
                    "to_column": fk[4]
                })

            schema[table] = {
                "columns": columns,
                "foreign_keys": foreign_keys
            }

    finally:
        connection.close()

    return schema



def generate_sql(question):
    """
    Convert natural language into SQL using Gemini.
    """

    value_context = get_database_value_context()
    schema = get_database_schema()

    prompt = f"""
You are an expert SQLite SQL query generator
for Media Wave Interactive Pvt. Ltd.

Your task is to convert the user's question
into a valid SQLite SELECT query.

DATABASE SCHEMA:
{json.dumps(schema, indent=2)}

ACTUAL DATABASE VALUES:
{json.dumps(value_context, indent=2)}

IMPORTANT RULES:

1. Generate only SQLite-compatible SQL.
2. Generate exactly one SELECT query.
3. Never generate INSERT, UPDATE, DELETE,
   DROP, ALTER, CREATE, PRAGMA or ATTACH.
4. Use only tables and columns present in the schema.
5. Use correct JOIN conditions.
6. Use parameter-free SQL for this initial prototype.
7. Do not invent missing columns or relationships.
8. Monetary values are stored in INR.
9. Timestamps are stored as UTC ISO-8601 strings.
10. The reporting period is from
    2026-07-01T00:00:00Z to 2026-11-25T23:59:59Z.
11. For November 2026, use timestamps from
    2026-11-01T00:00:00Z through
    2026-11-25T23:59:59Z when relevant.
12. Do not assume data exists outside its actual coverage.

IMPORTANT:
- SQL string comparisons must use the exact values stored in the database.
- Never assume the capitalization of categorical values.
- Do not invent status values.
- Use LEFT JOIN when the question requires including entities
  even when they have no matching records.
- Use COALESCE for aggregate results that may be NULL.
- Include every non-aggregated selected column in GROUP BY.

USER QUESTION:
{question}

Return JSON only, in this exact format:

{{
    "sql": "SELECT ...",
    "explanation": "Short explanation of the query"
}}
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.1,
            response_mime_type="application/json"
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    result = json.loads(response.text)

    sql = result.get("sql")

    if not sql:
        raise ValueError("Gemini did not generate SQL")

    return {
        "sql": sql.strip(),
        "explanation": result.get("explanation", "")
    }


def validate_sql(sql):
    """
    Parse SQL and allow exactly one SELECT statement.
    """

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
        raise ValueError(f"Invalid SQL syntax: {error}")

    return True


def ask_database(question):
    """
    Complete Text-to-SQL workflow.
    """

    generated = generate_sql(question)

    sql = generated["sql"]

    validate_sql(sql)

    result = execute_readonly_query(sql)

    return {
        "question": question,
        "sql": sql,
        "explanation": generated["explanation"],
        "result": result
    }

def get_database_value_context():
    categorical_columns = {
        "status",
        "tier",
        "severity",
        "kyc_status",
        "role",
        "department",
        "item_type"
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

            columns = cursor.execute(
                f'PRAGMA table_info("{table}")'
            ).fetchall()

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

                context[f"{table}.{column_name}"] = [
                    row[0] for row in values
                ]

        return context

    finally:
        conn.close()


if __name__ == "__main__":

    question = """
What is the total gross payout for each creator tier?
"""

    response = ask_database(question)

    print("\nUSER QUESTION:")
    print(response["question"])

    print("\nGENERATED SQL:")
    print(response["sql"])

    print("\nEXPLANATION:")
    print(response["explanation"])

    print("\nDATABASE RESULT:")

    for row in response["result"]["rows"]:
        print(row)
