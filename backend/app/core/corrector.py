import json

import anthropic

from app.core.config import settings


CORRECTION_SYSTEM_PROMPT = """You are an expert PostgreSQL debugger.

You will be given:
- The original natural language question from the user
- A SQL query that was generated for that question
- The exact error message returned by PostgreSQL when that query was executed
- The database schema

Your job:
1. Diagnose exactly why the query failed
2. Generate a corrected SQL query that will work
3. Explain what was wrong and what you changed

Rules:
- Generate ONLY valid PostgreSQL syntax
- Never use SELECT * unless the user explicitly asked for all fields
- Always use table aliases in JOINs
- Add LIMIT 100 to SELECT queries that could return many rows
- The corrected query must answer the original question

IMPORTANT: Respond ONLY with a valid JSON object. No markdown, no text outside the JSON.

Return this exact structure:
{
  "corrected_sql": "the fixed SQL query",
  "root_cause": "plain English explanation of why the original query failed",
  "what_changed": "specific description of what you changed and why",
  "confidence": "high | medium | low"
}"""


def _mock_correction(original_question: str, failed_sql: str, error_message: str) -> dict:
    question = original_question.lower()
    failed = failed_sql.lower()
    error = error_message.lower()

    if "orders" in question or "orders" in failed or "orders" in error:
        return {
            "corrected_sql": (
                "SELECT c.first_name, c.last_name, c.country, i.invoice_id, "
                "i.invoice_date, i.total "
                "FROM customer c "
                "JOIN invoice i ON c.customer_id = i.customer_id "
                "WHERE c.country = 'USA' "
                "ORDER BY i.invoice_date DESC "
                "LIMIT 100"
            ),
            "root_cause": (
                "The query referenced an orders table, but the Chinook schema "
                "stores purchases in the invoice table."
            ),
            "what_changed": (
                "Replaced orders with invoice, joined invoice to customer by "
                "customer_id, and filtered customers to country = 'USA'."
            ),
            "confidence": "high",
        }

    return {
        "corrected_sql": failed_sql,
        "root_cause": f"The database rejected the query with: {error_message}",
        "what_changed": "No deterministic mock fix matched this error.",
        "confidence": "low",
    }


def correct_sql(
    original_question: str,
    failed_sql: str,
    error_message: str,
    schema_text: str,
) -> dict:
    """
    Takes a failed SQL query and its error message.
    Returns a corrected SQL query with explanation.
    """
    api_key = settings.anthropic_api_key
    if api_key == "mock" or not api_key or api_key.startswith("your_api_key"):
        return _mock_correction(original_question, failed_sql, error_message)

    client = anthropic.Anthropic(api_key=api_key)
    user_message = f"""DATABASE SCHEMA:
{schema_text}

ORIGINAL QUESTION:
{original_question}

FAILED SQL QUERY:
{failed_sql}

POSTGRESQL ERROR MESSAGE:
{error_message}

Diagnose the error and generate a corrected SQL query."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=CORRECTION_SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": user_message}
        ]
    )

    raw_text = response.content[0].text.strip()

    if raw_text.startswith("```"):
        raw_text = raw_text.split("```")[1]
        if raw_text.startswith("json"):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    return json.loads(raw_text)
